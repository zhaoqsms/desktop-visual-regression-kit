"""Make synthetic images and matching metadata. No desktop or customer data."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("output", type=Path)
args = p.parse_args()
args.output.mkdir(parents=True, exist_ok=True)
names = ("before.png", "after.png", "before.json", "after.json", "baseline-record.json")
if any((args.output / name).exists() for name in names):
    p.error("Example outputs already exist; choose an empty directory.")
before = np.full((240, 480, 3), (245, 245, 245), dtype=np.uint8)
cv2.rectangle(before, (14, 14), (466, 55), (63, 75, 86), -1)
cv2.putText(before, "Synthetic desktop", (26, 41), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
cv2.rectangle(before, (32, 98), (206, 144), (180, 125, 60), -1)
cv2.putText(before, "Button", (65, 128), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
after = before.copy()
cv2.rectangle(after, (32, 98), (206, 144), (65, 110, 190), -1)
cv2.putText(after, "Button", (65, 128), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
context = {"Dpi": 96, "Theme": "light", "Scenario": "synthetic-demo", "Focus": "none", "Motion": "static"}
for name, img in (("before", before), ("after", after)):
    ok, arr = cv2.imencode(".png", img)
    if not ok:
        raise SystemExit("Cannot encode synthetic screenshot")
    (args.output / f"{name}.png").write_bytes(arr.tobytes())
    (args.output / f"{name}.json").write_text(json.dumps(context, indent=2), encoding="utf-8")
# This is only a fixture digest, not a real approver or actual baseline approval.
(args.output / "baseline-record.json").write_text(json.dumps({
    "approved_by": "synthetic-fixture-only",
    "sha256": hashlib.sha256((args.output / "before.png").read_bytes()).hexdigest()
}, indent=2), encoding="utf-8")
