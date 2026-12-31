---
name: desktop-visual-review
description: Review real desktop screenshots for readability, layout, focus, theme and DPI regressions. Compare same-state captures using local pixel metrics, region masks and difference images; not for design-only ideation or proving business behavior.
---

# Desktop visual review

Open the screenshots and confirm they represent the intended rendered window, capture scale, theme, scenario, focus and motion state. Review hierarchy, controls, text clipping, overlap, scrolling, focus and navigation in the relevant viewport. A screenshot is visual evidence, not proof that a command works.

For deterministic same-state comparisons, use [compare-native-screenshots.py](scripts/compare-native-screenshots.py). See the repository README for the capture metadata and CLI options. Choose local-fix, redesign, or regression according to the task. Match conditions and dimensions, record the reason for excluding dynamic rectangles, and inspect any differences inside and outside the requested region. Never manufacture a baseline or equate a matching SHA with a cryptographic approval signature. Only a baseline reviewed by a human is suitable for the regression mode.

Keep all inputs and outputs local unless separately authorized. Use fake data when preparing shareable screenshots; ignored areas are masked in generated comparison images, but other pixels may still contain confidential information. State what was visually verified and what needs actual interaction testing.
