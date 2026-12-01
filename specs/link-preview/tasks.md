# link-preview — Tasks

> Spec: `specs/link-preview/spec.md` · Design: `specs/link-preview/design.md`

- [x] **T1 Spec, design and tasks** — tier: main session
- [x] **T2 Card source and generator** — covers [R2] — tier: main session
  - files: `static/og/og-image.svg`, `scripts/og_image.py`, `static/og-image.png`, `static/og/og-image.svg.sha256`
  - done when: the PNG is 1200×627, has no text/EXIF chunks and was reviewed — test: `pytest tests/test_og_image.py`
- [x] **T3 Tags, copy and scan rule** — covers [R1, R3, R4] — tier: main session — (depends on T2)
  - files: `templates/base.html`, `src/roadmap/render.py`, `src/roadmap/leakscan.py`, `tests/test_og_image.py`
  - done when: every page has the tags; the scan accepts only `og-image.png` as binary — test: `pytest`, `roadmap eval-leaks`
- [ ] **T4 Publish and check the preview** — covers [all] — tier: main session — (depends on T3)
  - done when: publish and audit green; the live PNG returns 200 `image/png`; LinkedIn Post Inspector (owner) shows the image
