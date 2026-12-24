# public-projects — Tasks

> Spec: `specs/public-projects/spec.md` · Design: `specs/public-projects/design.md`

- [x] **T1 Spec, design and tasks** — tier: main session
- [x] **T2 Evidence, case page and validation** — covers [R1, R2, R3] — tier: main session
  - files: `src/roadmap/evidence.py`, `src/roadmap/transform.py`, `src/roadmap/validate.py`, `src/roadmap/cli.py`, `templates/partials/project_card.html`, `templates/partials/page_case.html`, `tests/`
  - follow: ADR-42, ADR-43
  - done when: `pytest tests/test_evidence.py tests/test_transform.py tests/test_validate.py tests/test_render.py`
- [x] **T3 Counts snapshot** — covers [R4] — tier: main session
  - files: `src/roadmap/metrics.py`, `src/roadmap/models.py`, `src/roadmap/placeholders.py`, `src/roadmap/cli.py`, `config/site.yaml`, `data/repo_metrics.json`, `tests/`
  - follow: ADR-44
  - done when: `pytest tests/test_metrics.py tests/test_placeholders.py tests/test_cli.py`
- [x] **T4 Case texts** — covers [R5, R6] — tier: main session
  - files: `content/cases/finance-app*.md`, `content/cases/agent-factory*.md`, `README.md`
  - done when: `pytest tests/test_content.py`
- [x] **T5 Sheet rows and publish** — covers [all] — tier: main session — (depends on T2–T4)
  - done when: PR merged, rows added, publish and audit green, both case pages live in EN and PT and every evidence link answers 200
- [x] **T6 Case diagrams** — covers [R7] — tier: main session
  - files: `diagrams/`, `static/diagrams/`, `specs/public-projects/`
  - done when: Archify `finalize` passes for both sources and `pytest tests/test_content.py tests/test_render.py`
