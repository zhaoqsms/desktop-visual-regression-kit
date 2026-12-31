import argparse
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np


def parse_rectangle(value: str) -> tuple[int, int, int, int]:
    try:
        x, y, width, height = map(int, value.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError("Use x,y,width,height in screenshot pixels.") from error
    if min(x, y) < 0 or min(width, height) < 1:
        raise argparse.ArgumentTypeError("Rectangle must have a nonnegative origin and a positive size.")
    return x, y, width, height


def read_image(path: Path) -> np.ndarray:
    image = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Could not decode {path}")
    return image


CONTEXT_KEYS = ("Dpi", "Theme", "Scenario", "Focus", "Motion")


def read_context(path: Path) -> dict:
    sidecar = path.with_suffix(".json")
    if not sidecar.is_file():
        raise ValueError("Capture metadata sidecar is required: " + sidecar.name)
    values = json.loads(sidecar.read_text(encoding="utf-8-sig"))
    if not isinstance(values, dict) or any(key not in values for key in CONTEXT_KEYS):
        raise ValueError("Capture metadata must contain Dpi, Theme, Scenario, Focus, Motion.")
    if type(values["Dpi"]) is not int or values["Dpi"] <= 0:
        raise ValueError("Dpi must be a positive integer.")
    if any(not isinstance(values[key], str) or not values[key].strip()
           for key in CONTEXT_KEYS[1:]):
        raise ValueError("Capture context values must be nonempty strings.")
    return {key: values[key] for key in CONTEXT_KEYS}


def verify_approval(path: Path, screenshot: Path) -> None:
    record = json.loads(path.read_text(encoding="utf-8-sig"))
    digest = hashlib.sha256(screenshot.read_bytes()).hexdigest()
    if not isinstance(record, dict) or not isinstance(record.get("approved_by"), str) or not record["approved_by"].strip() or str(record.get("sha256", "")).lower() != digest:
        raise ValueError("The approval record must identify the human reviewer and match the baseline SHA-256.")


def region_mask(shape: tuple[int, int], rectangles: list[tuple[int, int, int, int]]) -> np.ndarray:
    rows, columns = shape
    mask = np.zeros(shape, dtype=bool)
    for x, y, width, height in rectangles:
        if x + width > columns or y + height > rows:
            raise ValueError(f"Rectangle {(x, y, width, height)} exceeds image size {columns}x{rows}.")
        mask[y:y + height, x:x + width] = True
    return mask


def ssim_map(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    a, b = (cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32) for image in (before, after))

    def smooth(channel: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(channel, (11, 11), 1.5)

    mean_a, mean_b = smooth(a), smooth(b)
    av, bv, product = mean_a**2, mean_b**2, mean_a * mean_b
    var_a, var_b = np.maximum(0, smooth(a**2) - av), np.maximum(0, smooth(b**2) - bv)
    covariance = smooth(a * b) - product
    c1, c2 = (0.01 * 255)**2, (0.03 * 255)**2
    return np.clip(((2 * product + c1) * (2 * covariance + c2))
                   / ((av + bv + c1) * (var_a + var_b + c2)), -1, 1)


def summarize(change: np.ndarray, scope: np.ndarray, structure: np.ndarray, ssim_valid: np.ndarray) -> dict:
    yy, xx = np.nonzero(change & scope)
    observed = int(np.count_nonzero(scope))
    similarity = scope & ssim_valid
    return {
        "changed": int(xx.size),
        "eligible": observed,
        "ratio": round(xx.size / observed, 8) if observed else None,
        "ssim": round(float(structure[similarity].mean()), 8) if similarity.any() else None,
        "change_bounds": [int(xx.min()), int(yy.min()), int(xx.max()) + 1, int(yy.max()) + 1] if xx.size else None,
    }


def write_comparison(directory: Path, before: np.ndarray, after: np.ndarray,
                     delta: np.ndarray, changed: np.ndarray, excluded: np.ndarray) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    names = ("side-by-side", "heatmap", "marked-after")
    if any((directory / f"{name}.png").exists() or (directory / f"{name}.png").is_symlink() for name in names):
        raise ValueError("Refusing to overwrite existing comparison artifacts.")
    before, after = before.copy(), after.copy()
    before[excluded] = 0
    after[excluded] = 0
    heat_base = np.where(changed, delta, 0).astype(np.uint8)
    heat_color = cv2.applyColorMap(heat_base, cv2.COLORMAP_INFERNO)
    heat = np.where(changed[..., None], heat_color, 0).astype(np.uint8)
    marked = after.copy()
    if changed.any():
        groups = cv2.dilate(changed.astype(np.uint8), np.ones((9, 9), dtype=np.uint8))
        contours, _ = cv2.findContours(groups, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            x, y, width, height = cv2.boundingRect(contour)
            cv2.rectangle(marked, (x, y), (x + width - 1, y + height - 1), (35, 210, 255), 2)
    marked[excluded] = 0
    separator = np.full((before.shape[0], 8, 3), 32, dtype=np.uint8)
    outputs = {"side-by-side": np.hstack((before, separator, after)),
               "heatmap": heat, "marked-after": marked}
    for name, image in outputs.items():
        encoded, bytes_out = cv2.imencode(".png", image)
        if not encoded:
            raise ValueError(f"Cannot encode {name}")
        bytes_out.tofile(directory / f"{name}.png")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare screenshots from the same desktop capture state, locally.")
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--mode", choices=("local-fix", "redesign", "regression"), required=True)
    parser.add_argument("--expect-local-change", action="store_true")
    parser.add_argument("--approved-baseline", type=Path)
    parser.add_argument("--tolerance", type=int, choices=range(256), default=0, metavar="0-255")
    parser.add_argument("--region", type=parse_rectangle, action="append", default=[])
    parser.add_argument("--ignore", type=parse_rectangle, action="append", default=[])
    parser.add_argument("--output-dir", type=Path)
    options = parser.parse_args()
    if options.expect_local_change and (options.mode != "local-fix" or not options.region):
        parser.error("--expect-local-change requires local-fix mode and at least one observation region.")
    if options.mode == "regression":
        if options.approved_baseline is None:
            parser.error("Regression requires a human-approved baseline record.")
        verify_approval(options.approved_baseline, options.before)

    before, after = read_image(options.before), read_image(options.after)
    if before.shape != after.shape:
        parser.error("Screenshots must have identical dimensions and correspond to the same window state.")
    context_a, context_b = read_context(options.before), read_context(options.after)
    keys = CONTEXT_KEYS
    if any(context_a[key] != context_b[key] for key in keys):
        parser.error("Screenshot metadata declares different capture conditions.")

    shape = before.shape[:2]
    included = region_mask(shape, options.region) if options.region else np.ones(shape, dtype=bool)
    excluded = region_mask(shape, options.ignore)
    if not (included & ~excluded).any():
        parser.error("No pixels remain within the observation region.")
    delta = cv2.absdiff(before, after).max(axis=2)
    changed = (delta > options.tolerance) & ~excluded
    structure = ssim_map(before, after)
    ssim_valid = cv2.dilate(excluded.astype(np.uint8), np.ones((11, 11), dtype=np.uint8)) == 0
    aggregate = summarize(changed, included & ~excluded, structure, ssim_valid)
    outside = summarize(changed, ~included & ~excluded, structure, ssim_valid)
    local_ok = aggregate["changed"] > 0 and outside["changed"] == 0
    report = {
        "mode": options.mode,
        "opencv": cv2.__version__,
        "size": [shape[1], shape[0]],
        "matched_context": True,
        "context_keys": list(keys),
        "tolerance": options.tolerance,
        "observed": aggregate,
        "outside": outside,
        "regions": [{"rectangle": rect, **summarize(
            changed, region_mask(shape, [rect]) & ~excluded, structure, ssim_valid
        )} for rect in options.region],
        "ignored_rectangles": options.ignore,
    }
    if options.expect_local_change:
        report["expected_local_change"] = local_ok
    if options.output_dir:
        write_comparison(options.output_dir, before, after, delta, changed, excluded)
    print(json.dumps(report))
    if options.expect_local_change and not local_ok:
        raise SystemExit(1)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, cv2.error) as error:
        raise SystemExit(f"Comparison refused: {error}") from None
