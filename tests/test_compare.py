import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import cv2
import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "desktop-visual-review/scripts/compare-native-screenshots.py"
META = {"Dpi": 96, "Theme": "light", "Scenario": "demo", "Focus": "none", "Motion": "static"}


class CompareTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.before = self.root / "before.png"
        self.after = self.root / "after.png"
        self.a = np.full((64, 80, 3), 40, dtype=np.uint8)
        self.b = self.a.copy()
        self.b[10:20, 10:20] = 200
        self.write(self.before, self.a)
        self.write(self.after, self.b)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, data, meta=META):
        self.assertTrue(cv2.imwrite(str(path), data))
        path.with_suffix(".json").write_text(json.dumps(meta), encoding="utf-8")

    def run_cli(self, *args, code=0, mode="local-fix"):
        p = subprocess.run([sys.executable, "-B", str(SCRIPT), str(self.before), str(self.after),
                            "--mode", mode, *map(str, args)], capture_output=True, text=True)
        self.assertEqual(p.returncode, code, p.stderr + p.stdout)
        return json.loads(p.stdout) if p.stdout.startswith("{") else p.stderr

    def test_exact_mask_and_bounds(self):
        result = self.run_cli()
        self.assertEqual(result["observed"]["changed"], 100)
        self.assertEqual(result["observed"]["change_bounds"], [10, 10, 20, 20])
        self.assertEqual(result["observed"]["eligible"], 5120)
        self.assertLess(result["observed"]["ssim"], 1)

    def test_identical(self):
        self.write(self.after, self.a)
        result = self.run_cli()
        self.assertEqual(result["observed"]["ssim"], 1.0)
        self.assertEqual(result["observed"]["changed"], 0)

    def test_tolerance_and_ignore(self):
        self.assertEqual(self.run_cli("--tolerance", 160)["observed"]["changed"], 0)
        self.assertEqual(self.run_cli("--ignore", "10,10,10,10")["observed"]["changed"], 0)

    def test_local_change_and_outside(self):
        args = ("--region", "10,10,10,10", "--expect-local-change")
        self.assertTrue(self.run_cli(*args)["expected_local_change"])
        self.b[40:45, 40:45] = 240
        self.write(self.after, self.b)
        result = self.run_cli(*args, code=1)
        self.assertEqual(result["outside"]["changed"], 25)
        self.assertFalse(result["expected_local_change"])

    def test_metadata_missing(self):
        self.after.with_suffix(".json").unlink()
        self.assertIn("metadata sidecar", self.run_cli(code=1))

    def test_metadata_incomplete(self):
        self.write(self.after, self.b, {k: v for k, v in META.items() if k != "Focus"})
        self.assertIn("metadata must contain", self.run_cli(code=1))

    def test_context_mismatch_and_size(self):
        self.write(self.after, self.b, {**META, "Dpi": 144})
        self.assertIn("different capture conditions", self.run_cli(code=2))
        self.write(self.after, self.b[:40])
        self.assertIn("identical dimensions", self.run_cli(code=2))

    def test_ignored_output_pixels_are_masked(self):
        out = self.root / "artifacts"
        self.run_cli("--ignore", "10,10,10,10", "--output-dir", out)
        side = cv2.imread(str(out / "side-by-side.png"))
        marked = cv2.imread(str(out / "marked-after.png"))
        heat = cv2.imread(str(out / "heatmap.png"))
        self.assertTrue((side[10:20, 10:20] == 0).all())
        self.assertTrue((side[10:20, 98:108] == 0).all())
        self.assertTrue((marked[10:20, 10:20] == 0).all())
        self.assertTrue((heat[10:20, 10:20] == 0).all())
        self.assertIn("overwrite", self.run_cli("--output-dir", out, code=1))

    def test_regression_requires_baseline_digest(self):
        self.assertIn("approved baseline", self.run_cli(mode="regression", code=2))
        record = self.root / "approval.json"
        record.write_text(json.dumps({"approved_by": "synthetic-reviewer", "sha256": "0" * 64}))
        self.assertIn("baseline SHA-256", self.run_cli("--approved-baseline", record, mode="regression", code=1))
        record.write_text(json.dumps({"approved_by": "synthetic-reviewer",
                                      "sha256": hashlib.sha256(self.before.read_bytes()).hexdigest()}))
        self.assertEqual(self.run_cli("--approved-baseline", record, mode="regression")["observed"]["changed"], 100)

    def test_empty_observation_refused(self):
        self.assertIn("No pixels remain", self.run_cli("--region", "10,10,10,10",
                                                       "--ignore", "10,10,10,10", code=2))

    def test_invalid_rectangle_refused(self):
        self.assertIn("exceeds image", self.run_cli("--region", "70,50,40,40", code=1))

    def test_invalid_capture_file_refused(self):
        self.after.write_bytes(b"not an image")
        self.assertIn("Could not decode", self.run_cli(code=1))


if __name__ == "__main__":
    unittest.main()
