# Desktop Visual Regression Kit

A local screenshot review tool and a reusable desktop visual-review Skill.
Compare actual rendered screenshots from the same state without running an
AI model, sending images to a service, or relying on an application-specific
framework.

> **v0.1.0.** Source-only release. No actual product screenshots, private Git
> history, customer data, credentials, or bundled dependency binaries are included.

## Features
- Pixel change counts and ratios, change bounds and grayscale SSIM.
- Region-specific observation and exclusion masks; outside-region change reporting.
- Optional local side-by-side, difference heatmap and marked screenshot.
- Strict matched capture metadata and a baseline-record digest check.
- A self-contained Skill for coding assistants to review native desktop screenshots.

## Quick start

Python 3.12 is tested on Linux. The comparator operates on image files rather
than Windows APIs; native Windows execution has not yet been independently
tested. The example only draws synthetic graphics.

```sh
python -m venv .venv
# Activate the virtual environment for your OS.
python -m pip install -r requirements.txt
python examples/generate_demo.py outputs/demo
python desktop-visual-review/scripts/compare-native-screenshots.py \
  outputs/demo/before.png outputs/demo/after.png --mode local-fix \
  --region 32,98,175,47 --expect-local-change --output-dir outputs/comparison
python -m unittest discover -s tests -v
```

Each capture has an adjacent JSON sidecar, for example `before.json`:
```json
{"Dpi":96,"Theme":"light","Scenario":"demo","Focus":"none","Motion":"static"}
```
Use the actual capture conditions, not placeholders to fake a match. Dpi is a
positive integer; all other fields are nonempty strings. Dimensions and all five
conditions must match. The report does not copy these context values into output.

- `--mode local-fix`: specify one or more `--region x,y,width,height`. If
  `--expect-local-change` is set, success requires a nonempty observed change and
  no change outside the observed area, after tolerance and masks.
- `--mode redesign`: report metrics for a matched state without expecting pixel
  locality.
- `--mode regression --approved-baseline record.json`: require a baseline review
  record with a nonempty `approved_by` and the baseline PNG's SHA-256 as
  `sha256`. The digest verifies image identity, **not** reviewer identity or
  signature; the record must come from the actual review workflow. This mode
  reports differences; it is not an automatic approval.
- `--tolerance 0-255`: ignore per-pixel channel differences no greater than
  the specified threshold (default 0).
- `--ignore`: exclude dynamic rectangles. They are also blacked out in
  optional output images. Record why each exclusion is valid; this is not a
  general-purpose confidential-data detector.
- `--output-dir`: images are created only on request; existing comparison
  artifacts are not overwritten. Inspect outputs before sharing.

The tool cannot judge aesthetics, semantics, data accuracy, accessibility or
whether a particular command actually worked. It supplements human/agent
review and real interaction tests. No fixed SSIM threshold implies universal
visual correctness.

## Skill

Copy the `desktop-visual-review` directory into the skill location supported
by your coding assistant (for example, a project-local skills directory).
The SKILL.md is independent of any private project conventions.

## Tests and dependencies

12 synthetic tests cover identical images, exact changes, tolerance, masks,
region limits, metadata, dimensions, baseline digest, missing/invalid inputs,
masked artifacts, and the no-overwrite guard. No cloud or model calls. Tested
with Python 3.12, numpy 2.6.0, opencv-python-headless 4.14.0.94.
See THIRD_PARTY_NOTICES.md. Only this project's source files are distributed; dependencies are installed separately.

## License

[MIT](LICENSE), copyright 2027 zhaoqsms.
