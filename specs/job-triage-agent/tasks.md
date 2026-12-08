# job-triage-agent — Tasks

> Spec: `specs/job-triage-agent/spec.md` · Design: `specs/job-triage-agent/design.md`

- [x] **T1 Spec, design and tasks** — tier: main session
- [x] **T2 Case copy, diagram and metrics** — covers [R1, R3, R4, R5] — tier: main session
  - files: `content/cases/job-triage-agent*.md`, `diagrams/job-triage-agent.architecture.json`, `static/diagrams/job-triage-agent*.svg`, `config/site.yaml`, `data/evidence.json`
  - done when: no forbidden term in the case files or diagrams — test: `pytest tests/test_content.py`
- [x] **T3 Redirect from the old URL** — covers [R6] — tier: main session
  - files: `src/roadmap/config.py`, `src/roadmap/render.py`, `templates/redirect.html`, `static/lang.js`, `tests/test_render.py`, `tests/test_config.py`
  - done when: the redirect page is written, passes the leak scan and keeps query and hash — test: `pytest`, `roadmap eval-leaks`
- [ ] **T4 Sheet cells** — covers [R1, R2, R3] — tier: owner
  - done when: the `Publico` cells listed in the PR are updated right after the merge
- [ ] **T5 Publish and check** — covers [all] — tier: main session — (depends on T2–T4)
  - done when: publish and audit green; the live pages (EN and PT) have no forbidden term; the old URL redirects with `?lang=pt` and an anchor
