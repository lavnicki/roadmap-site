# external-links-new-tab — Tasks

> Spec: `specs/external-links-new-tab/spec.md` · Design: `specs/external-links-new-tab/design.md`

- [x] **T1 Spec, design and tasks** — tier: main session
- [x] **T2 String, CSS and templates** — covers [R1, R2, R3] — tier: light
  - files: `config/strings.yaml`, `static/style.css`, `templates/partials/hero.html`, `templates/partials/how_it_works.html`, `templates/partials/project_card.html`, `templates/partials/page_case.html`, `templates/partials/course_list.html`, `templates/partials/how_it_runs.html`
  - inputs/outputs:
    - `config/strings.yaml`: add `link.new_tab: "(opens in a new tab)"` under `en` and `link.new_tab: "(abre em nova guia)"` under `pt`, next to the other keys.
    - `static/style.css`: add `.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0; }` near the `.skip` rule.
    - In each template, every `<a>` whose `href` is an external URL (`link.url`, `config.repo_url` in how_it_works, `project.demo_url`, `project.repo_url`, `course.credential_url`, `claim.evidence_url`): add `target="_blank"` before `rel="noopener"`, and append `<span class="sr-only"> {{ t["link.new_tab"] }}</span>` as the last child, just before `</a>`.
  - follow: ADR-39
  - do not touch: any `<a>` whose `href` starts with `#`, `../`, `{{ project.case_path }}`, `{{ linked.case_path }}` or `{{ dir }}` (internal); `src/`; Markdown content.
  - done when: the built site matches the spec — test: `pytest`
- [x] **T3 Render test** — covers [R1, R2, R3] — tier: light — [parallel with T2]
  - files: `tests/test_render.py`
  - inputs/outputs: new test `test_external_links_open_in_new_tab(site)` using the `site` fixture: for every `*.html` under `out`, parse with `html.parser.HTMLParser` (stdlib); for each `<a>`: if `href` starts with `http://` or `https://`, assert `target == "_blank"`, `"noopener"` in `rel.split()`, and that the anchor contains a `span` with class `sr-only`; otherwise assert there is no `target`. Also assert at least one external link was seen, and that the PT block text contains "abre em nova guia".
  - do not touch: other tests, fixtures.
  - note: two older asserts in `test_render.py` matched the exact `href=... rel="noopener"` markup and were updated by the main session (missed in the breakdown).
  - done when: fails before T2, passes after — test: `pytest tests/test_render.py -k external_links`
- [x] **T4 Publish and check** — covers [all] — tier: main session — (depends on T2, T3)
  - done when: `pytest` and `roadmap eval-leaks` green; PR merged; publish and audit green; on the live site, LinkedIn and GitHub open in a new tab
  - result (2026-12-01): PR #20 merged; publish green; audit green on rerun (first run hit a transient HTTPError right after the deploy); live LinkedIn, GitHub, repo and demo buttons have `target="_blank"`.
