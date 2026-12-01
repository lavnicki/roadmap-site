# i18n-pt-en — Tasks

Conventions: run `pytest`, `ruff check .`, `ruff format --check .` before each commit. Commit as `feat(i18n): ... (Tn)`. Never write real forbidden terms, client or employer names in tests or evals; use the fictitious ones already in the suite (QZX, KRV, acme-corp…). Spec: `specs/i18n-pt-en/spec.md`; design and ADR-18..21: `specs/i18n-pt-en/design.md`.

- [x] T1 Sheet PT columns in extract, parse and models — covers [R3] — tier: standard
  - files: `src/roadmap/extract.py`, `src/roadmap/parse.py`, `src/roadmap/models.py`, `tests/test_parse.py`, `tests/test_models.py`, fixtures under `tests/fixtures/` that hold a `Publico` header.
  - inputs/outputs: range `Publico!A1:Q`; `PUBLICO_HEADER` appends `"nome_pt", "descricao_pt"`; a header equal to `PUBLICO_HEADER[:15]` is accepted (PT fields `None`); `PublicoRow.nome_pt: str | None`, `PublicoRow.descricao_pt: str | None` (empty or whitespace → `None`, same as `_opt`).
  - follow: ADR-21.
  - do not touch: the private-column canary logic, other tabs' parsing.
  - done when: 17-column and 15-column headers both parse; any other header still yields the existing header error — test: `pytest tests/test_parse.py tests/test_models.py`.

- [x] T2 PT fields in the published model and transform warnings — covers [R3] — tier: standard — (depends on T1)
  - files: `src/roadmap/models.py`, `src/roadmap/transform.py`, `tests/test_transform.py`.
  - inputs/outputs: `Competency.name_pt`, `Competency.description_pt`, `Course.name_pt`, `Module.name_pt`, `Project.title_pt`, `Project.description_pt`, all `str | None = None`, filled from `nome_pt` / `descricao_pt`. For every published row and each PT field that is `None` while its EN field is non-empty, append an `Issue` with a warning severity (reuse the existing warning severity in `models.Issue`; if none exists, add `severity: Literal["error", "warning"] = "error"` and make sure warnings never fail validation) and message `missing PT translation: <tipo> <id> <field>`.
  - follow: ADR-21.
  - do not touch: KPI and status rules (ADR-10).
  - done when: an old `data/published.json` still loads; warnings are produced and do not stop the build — test: `pytest tests/test_transform.py tests/test_models.py`.

- [x] T3 String catalog and i18n helpers — covers [R4] — tier: standard — [parallel with T1]
  - files: `config/strings.yaml` (new), `src/roadmap/i18n.py` (new), `tests/test_i18n.py` (new).
  - inputs/outputs: `strings.yaml` has top-level `en:` and `pt:` maps. Keys: every hard-coded visible string in `templates/**/*.html` today (section titles, eyebrows, KPI labels, `status.in_progress`, `status.done`, `status.not_started`, footer, skip link, `toggle.label`, figcaptions, diagram alt texts, "How this site works" step labels and notes, "last run", "Data last updated", "Source code"). The PT values are a first draft (Brazilian Portuguese). Functions: `load_strings(path: Path) -> dict[str, dict[str, str]]` raises `ValueError` if the key sets differ; `localized(obj: object, field: str, lang: str) -> str`; `fmt_hours(v: float, lang) -> str` (`12.0` / `12,0`); `fmt_pct(v: float, lang)` (`38.5%` / `38,5%`); `fmt_month_year(d: date, lang)` (`Sep 2026` / `set. 2026`).
  - follow: ADR-18, ADR-21.
  - do not touch: templates (T5 does).
  - done when: key-equality, fallback and formatter tests pass — test: `pytest tests/test_i18n.py`.

- [x] T4 PT block in site config — covers [R4] — tier: light — [parallel with T1, T3]
  - files: `src/roadmap/config.py`, `config/site.yaml`, `tests/test_cli.py` or a new `tests/test_config.py`.
  - inputs/outputs: `SiteConfigPt(headline: str, summary: str, languages: list[str])`; `SiteConfig.pt: SiteConfigPt | None = None`. Add a draft `pt:` block to `site.yaml` (no school name in `languages`).
  - follow: ADR-21; memory rule: the English school name never appears.
  - do not touch: other config keys.
  - done when: config loads with and without `pt:` — test: `pytest tests/test_config.py`.

- [x] T5 Render both languages — covers [R1, R4] — tier: strong — (depends on T2, T3, T4)
  - files: `src/roadmap/render.py`, `src/roadmap/chart.py`, `templates/base.html`, `templates/index.html`, `templates/case.html`, `templates/partials/*.html` (new `page_index.html`, `page_case.html`), `tests/test_render.py`, `tests/test_chart.py`.
  - inputs/outputs: per design "Components" and "Flow"; each page has two `div.lang-block` (EN visible, PT `hidden`); ids suffixed `-pt` in the PT block; `<html data-title-en=… data-title-pt=…>`; the toggle markup is `hidden`; about/case PT read from `*.pt.md` with EN fallback + warning; chart labels per language.
  - follow: ADR-18, ADR-20.
  - do not touch: leak scan, workflows.
  - done when: rendered index and case pages contain both blocks, all ids are unique, EN block text is unchanged versus `main` (snapshot comparison of the EN block), PT block uses PT strings and formats — test: `pytest tests/test_render.py tests/test_chart.py`.

- [x] T6 `lang.js` and toggle styles — covers [R1, R2] — tier: standard — (depends on T5)
  - files: `static/lang.js` (new), `static/style.css`, `src/roadmap/render.py` (copy the file), `tests/test_render.py`.
  - inputs/outputs: behavior in design "Flow" steps 1–4; `localStorage` access in try/catch; no external dependency; under 2 KB. Toggle styled to match the existing `.button`/mono style; visible focus.
  - follow: ADR-18, ADR-19.
  - do not touch: templates other than what T5 created.
  - done when: `lang.js` is copied to the output; manual check in a browser: `?lang=pt`, saved choice, EN default, storage blocked, hash mapping — test: `pytest tests/test_render.py` + manual checklist in the PR.

- [x] T7 Script allowlist and CSP — covers [R5] — tier: strong — (depends on T5) — [parallel with T6]
  - files: `src/roadmap/leakscan.py`, `templates/base.html` (CSP meta), `evals/` (new cases), `tests/test_leakscan.py`, `tests/test_leak_evals.py`.
  - inputs/outputs: HTML may contain exactly one `<script src="(../)*lang.js" defer></script>` and no inline script or `on[a-z]+=` attribute; otherwise a finding "active content in HTML". New eval cases: inline script, foreign script `src`, `onclick=`, forbidden fictitious term only inside the PT block, clean page with the allowed script (negative).
  - follow: ADR-19, ADR-09.
  - do not touch: existing eval cases and their labels.
  - done when: the suite is 100% recall and precision — test: `pytest tests/test_leakscan.py tests/test_leak_evals.py` and `roadmap eval-leaks`.

- [x] T8 Content rules over PT files — covers [R5] — tier: light — [parallel with T6, T7]
  - files: `tests/test_content.py`.
  - inputs/outputs: the case parametrization includes `content/cases/*.pt.md`; the about text rules (if any) include `about.pt.md`.
  - do not touch: the rule lists.
  - done when: tests collect the PT files — test: `pytest tests/test_content.py -v`.

- [x] T9 PT content drafts — covers [R4, R6] — tier: strong — (depends on T8)
  - files: `content/about.pt.md`, `content/cases/job-search-agent.pt.md` (new), `content/about.md`, `config/strings.yaml` ("serve" step note).
  - inputs/outputs: faithful PT translation; "no JavaScript and no cookies" becomes "the only script is a language toggle; no cookies, no tracking" in both languages; the leak-case count matches the suite after T7. The case PT text follows every case content rule (no job platform names, no excluded-company list).
  - follow: memory content rules; ADR-19.
  - done when: owner approves the text in the PR — test: `pytest tests/test_content.py tests/test_render.py`.

- [x] T10 Translation warnings in the job summary — covers [R3] — tier: light — (depends on T2)
  - files: `src/roadmap/cli.py`, `.github/workflows/publish.yml`.
  - inputs/outputs: the build prints warnings as `::warning::missing PT translation: …` and appends a "Missing PT translations" list to `$GITHUB_STEP_SUMMARY` when the variable is set. Exit code unchanged.
  - do not touch: other workflow steps, auth.
  - done when: `tests/test_cli.py` covers both outputs with a temp summary file — test: `pytest tests/test_cli.py`.

- [x] T11 Sheet columns (owner, manual) — covers [R3] — tier: light — (depends on T1 merged)
  - Add headers `nome_pt` (P1) and `descricao_pt` (Q1) in `Publico`; fill the published rows (Claude can draft). Done when the next publish has no PT warnings.

- [x] T12 Docs — covers [R6] — tier: light — (depends on T9)
  - files: `README.md` (sheet layout and the PT columns, the toggle, the script policy), `specs/roadmap-site/spec.md` (a "revision 2026-11-30" note pointing to this spec).
  - done when: README describes columns P/Q and `?lang=pt`.

- [x] T13 Verify on the live site — covers [R1, R2, R5] — tier: strong — (depends on all)
  - After merge and publish: `?lang=pt`, toggle, no-JS view, devtools shows no CSP violation, `roadmap audit-live` green.
  - Done 2026-12-01: owner checked EN/PT and the toggle in a real browser; T11 columns P/Q filled with no PT warnings.
