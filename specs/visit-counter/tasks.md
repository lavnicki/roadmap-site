# visit-counter — Tasks

> Spec: `specs/visit-counter/spec.md` · Design: `specs/visit-counter/design.md`

- [x] **T1 Spec, design and tasks** — tier: main session
- [x] **T2 Config, template, script and scan** — covers [R1, R2, R3, R4, R5] — tier: main session
  - files: `config/site.yaml`, `config/guardrails.yaml`, `src/roadmap/config.py`, `templates/base.html`, `static/lang.js`, `src/roadmap/leakscan.py`, `README.md`
  - follow: ADR-40
  - done when: `pytest` and `roadmap eval-leaks` green
- [x] **T3 Tests** — covers [R1, R2, R3, R4, R5] — tier: main session
  - files: `tests/test_config.py`, `tests/test_render.py`, `tests/test_leakscan.py`
  - done when: they fail without T2 and pass with it
- [x] **T4 Publish and check** — covers [all] — tier: main session — (depends on T2, T3)
  - done when: PR merged; publish and audit green; a visit to the live site shows up in the dashboard
  - result (2026-12-02): PR #22 merged; publish and audit green; live page has `data-count` and the counter origin in `img-src`; the owner saw a visit from a private window in the dashboard.
