# roadmap-site — Tasks

> Phase 4, 2026-11-27. Each task must be executable **without access to the conversation**: read it together with `spec.md` (requirements R*, RNF-Q rules) and `design.md` (ADR-*, "Data model", "Calculation rules").
> Code root: `c:\Users\lucas\projetos\roadmap-site\` (the repo is public; never commit real spreadsheet data, credentials or forbidden terms).
> General conventions (apply to all tasks): Python 3.12, `from __future__ import annotations`, full typing, pydantic v2, tests in `pytest`, lint with `ruff check .` (config in T1). Site texts in English; comments and docstrings in English. Spreadsheet literals (tab, column and status names, fixture values) stay in Portuguese.

## Dependency graph

```
T1 ─┬─ T2 ─┬─ T4 ─┬─ T5 ──┐
    │      │      ├─ T6* ─┤
    │      │      └─ T7 ──┤
    ├─ T3 ─┘              ├─ T8* ─┬─ T10 ─┐
    │                     │       └───────┼─ T11 ─┐
    │                     └─ T9* ─────────┤       ├─ T13 ─ T14 ─ T16 (manual) ─ T17*
    └─ T12 (after T2) ────────────────────┴───────┘
    T15 (after T1, parallel to everything)
```
`*` = strong tier (main session).

---

- [x] **T1 Project scaffold** — covers [R6, A5] — tier: light
  - files (create): `pyproject.toml`, `.gitignore`, `README.md` (title + 1 paragraph + "Status: work in progress" only), `src/roadmap/__init__.py` (empty), `config/site.yaml`, `tests/__init__.py` (empty), `tests/conftest.py` (empty)
  - `pyproject.toml`: project `roadmap-site`, version `0.1.0`, `requires-python = ">=3.12"`, build backend `hatchling`, package in `src/roadmap`. Dependencies: `google-api-python-client>=2.150`, `google-auth>=2.35`, `pydantic>=2.9`, `jinja2>=3.1`, `markdown-it-py>=3.0`, `pyyaml>=6.0`. `dev` extra: `pytest>=8`, `ruff>=0.7`. Script: `roadmap = "roadmap.cli:main"`. `[tool.ruff] line-length = 100`, `target-version = "py312"`, `[tool.ruff.lint] select = ["E","F","I","UP","B"]`. `[tool.pytest.ini_options] testpaths = ["tests"]`.
  - `.gitignore`: `dist/`, `.venv/`, `__pycache__/`, `*.egg-info/`, `.env`, `*.sa.json`, `secrets/`, `.pytest_cache/`, `.ruff_cache/`
  - `config/site.yaml` (exactly these keys; placeholder values):
    ```yaml
    name: "Lucas Lavnicki"
    headline: "Senior Data Engineer → AI Data Engineer"
    summary: "TODO: 1–2 sentences in English."
    links:
      - { label: "LinkedIn", url: "https://www.linkedin.com/in/TODO" }
      - { label: "GitHub", url: "https://github.com/TODO" }
    start_year: 2026
    chart_min_weeks: 4
    base_url: "https://TODO.github.io/roadmap-site/"
    repo_url: "https://github.com/TODO/roadmap-site"
    ```
  - Run `git init` in `roadmap-site/` (the `specs/` directory already exists and goes into the repo).
  - do not touch: `specs/`
  - done when: `python -m venv .venv && .venv/Scripts/pip install -e ".[dev]"` installs without errors and `ruff check .` passes — test: `.venv/Scripts/python -c "import roadmap"`

- [x] **T2 Pydantic models + config** — covers [R1–R4, R8] — tier: standard — (depends on T1) — [parallel with T3]
  - files (create): `src/roadmap/models.py`, `src/roadmap/config.py`, `tests/test_models.py`
  - `models.py` must contain exactly (all `BaseModel` with `model_config = ConfigDict(frozen=True, extra="forbid")`):
    - `Status = Literal["Done", "Planned", "Missed"]`
    - `RawSheets`: `publico: list[list[str]]`, `cronograma_totals: list[list[str]]`, `cronograma_left: list[list[str]]`, `cronograma_right: list[list[str]]`, `modules: list[list[str]]` (raw values of each range in the design, "Extraction")
    - `Issue`: `tab: str`, `row: int | None`, `rule: Literal["Q1","Q2","Q3","Q4","Q5","Q6","Q7","Q8"]`, `message: str`; method `def format(self) -> str` → `"[Q3] Cronograma row 12: <message>"` (without `row` → `"[Q3] Cronograma: <message>"`)
    - `CronogramaTotals`: `planned: float`, `done: float`, `missed: float`
    - `CronogramaRow`: `row: int`, `date: datetime.date`, `course: str`, `hours: float`, `status: Status`
    - `ModuleRow`: `row: int`, `number: int`, `status: Literal["Done", "Planned"]`
    - `PublicoRow`: `row: int`, `tipo: Literal["competencia","curso","projeto","modulo"]`, `id: str`, `publicar: bool`, `ordem: int`, `nome_en: str`, `descricao_en: str | None`, `competencias: list[str]`, `provedor: str | None`, `cronograma_key: str | None`, `url: str | None`, `credencial_url: str | None`, `stack: list[str]`, `pai: str | None`, `status_manual: Literal["Done"] | None`, `horas_manual: float | None`
    - `ParsedSheets`: `totals: CronogramaTotals`, `cronograma: list[CronogramaRow]`, `modules: list[ModuleRow]`, `publico: list[PublicoRow]`
    - Published models, with the fields exactly as in the design JSON ("Published model"): `Link`, `Profile`, `Kpis`, `Module` (`id, name, status`), `Competency`, `Course`, `Project`, `WeeklyPoint`, `PublishedData` (`schema_version: Literal[1] = 1`, `data_updated_at: datetime.date`, `profile`, `kpis`, `competencies`, `courses`, `projects`, `weekly`). Competency status: `Literal["Not started","In progress","Done","Planned"]`; course status: `Literal["Planned","In progress","Done"]`.
  - `config.py`: `class SiteConfig(BaseModel)` with the keys of `config/site.yaml` (`links: list[Link]`) and `def load_config(path: Path) -> SiteConfig` (yaml.safe_load).
  - follow: design "Data model"; ADR-07 (`data_updated_at`)
  - do not touch: other modules
  - done when: the tests cover `Issue.format` (with and without row), `extra="forbid"` rejecting an unknown field and `load_config("config/site.yaml")` — test: `pytest tests/test_models.py -q`

- [x] **T3 Synthetic fixtures** — covers [R1–R4, R8, RNF-Q] — tier: light — (depends on T1) — [parallel with T2]
  - files (create): `tests/fixtures/valid.json`, `tests/fixtures/content/cases/private-proj.md`, `tests/fixtures/content/about.md`, `tests/fixtures/EXPECTED.md`
  - `valid.json` = object with the 5 keys of `RawSheets`; each value is a list of rows (list of strings), exactly:
    - `cronograma_totals`: `[["Horas planejadas","22,0"],["Horas concluídas","15,0"],["Horas não feitas","1,0"]]`
    - `cronograma_left` (row 1 = header): `["Data","Dia","Curso"]`, then, in order: `28/12,Seg,Curso Alpha` · `29/12,Ter,Interno X` · `30/12,Qua,Curso Alpha` · `05/01,Seg,Curso Beta` · `06/01,Ter,Interno X` · `12/01,Seg,Curso Alpha` · `19/01,Seg,Curso Beta` · `26/01,Seg,Curso Alpha` · `27/01,Ter,Curso Beta` · `28/01,Qua,Curso Gamma`
    - `cronograma_right`: `["Horas","Status"]`, then, in the same order: `2,0 Feito` · `1,0 Não feito` · `3,0 Feito` · `4,0 Feito` · `2,0 Feito` · `1,5 Feito` · `2,5 Feito` · `3,0 A fazer` · `2,0 A fazer` · `1,0 A fazer` (each row is `["2,0","Feito"]` etc.)
    - `modules`: `[["Módulo","Tema","Horas","Status"],["1","Fundamentos","14","Feito"],["2","Avançado","14","A fazer"]]`
    - `publico`: header `["tipo","id","publicar","ordem","nome_en","descricao_en","competencias","provedor","cronograma_key","url","credencial_url","stack","pai","status_manual","horas_manual"]`, then the rows (empty fields = `""`):
      1. `competencia, data-platforms, sim, 1, Data Platforms, Building batch and streaming data platforms.`
      2. `competencia, llm-engineering, sim, 2, LLM Engineering, Building data pipelines for LLM applications.`
      3. `competencia, secret-comp, não, 3, Secret Competency, Hidden.`
      4. `curso, alpha, sim, 1, Alpha Course, , data-platforms, Provider A, Curso Alpha`
      5. `curso, beta, sim, 2, Beta Course, , data-platforms, Provider B, Curso Beta`
      6. `curso, delta, sim, 3, Delta Certification, , data-platforms, Provider D, , , https://example.com/cred/delta, , , Done, "10,0"`
      7. `curso, gamma, não, 4, Gamma Course, , data-platforms, Provider G, Curso Gamma`
      8. `projeto, public-proj, sim, 1, Public Project, A public demo pipeline., data-platforms, , , https://github.com/example/public-proj, , Python;Airflow`
      9. `projeto, private-proj, sim, 2, Private Project, A private agent project., llm-engineering, , , , , Python;LLM`
      10. `projeto, hidden-proj, sim, 3, Hidden Project, Must not appear., secret-comp, , , https://github.com/example/hidden, , Python`
      11. `modulo, alpha-m1, sim, 1, Module 1 – Foundations, , , , , , , , alpha`
      12. `modulo, alpha-m2, sim, 2, Module 2 – Advanced, , , , , , , , alpha`
  - `private-proj.md`: `# Private Project` + 3 short sections `## Problem`, `## Architecture`, `## Results` with generic English text. `about.md`: 2 generic paragraphs about the pipeline.
  - `EXPECTED.md`: copy the "Expected values" block below verbatim (it is the oracle for T8 and T13).
  - **Expected values** (with `start_year=2026`, `today=2027-02-01`, `chart_min_weeks=4`):
    - Dates: rows 28/12–30/12 → 2026; 05/01 onward → 2027.
    - Reconciliation: Σ Feito = 15.0; Σ Não feito = 1.0; Σ all = 22.0 → matches the totals.
    - alpha: done 6.5, planned 9.5, In progress, modules `alpha-m1` Done and `alpha-m2` Planned. beta: done 6.5, planned 8.5, In progress. delta: done 10.0, planned 10.0, Done (manual), credential_url filled. gamma, Interno X and the Missed row: absent.
    - data-platforms: done 23.0, planned 28.0, pct 82.1, In progress, courses `[alpha, beta, delta]`, projects `[public-proj]`. llm-engineering: planned 0 → status Planned, pct null, courses `[]`, projects `[private-proj]`. secret-comp and hidden-proj: absent.
    - KPIs: hours_done 23.0; hours_planned_total 28.0; pct_plan 82.1; courses_done 1; courses_total 3; study_start 2026-12-28.
    - weekly (only Cronograma hours, no manual): `2026-12-28 → 5.0`; `2027-01-04 → 9.0`; `2027-01-11 → 10.5`; `2027-01-18 → 13.0` (4 weeks ≥ 4, so the chart appears).
  - do not touch: `src/`
  - done when: `python -c "import json;d=json.load(open('tests/fixtures/valid.json',encoding='utf-8'));assert set(d)=={'publico','cronograma_totals','cronograma_left','cronograma_right','modules'};assert len(d['cronograma_left'])==len(d['cronograma_right'])==11;assert len(d['publico'])==13"` passes

- [x] **T4 Parsing (pt-BR, dates, status, Publico tab)** — covers [RNF-Q 1–4, A3] — tier: standard — (depends on T2, T3)
  - files (create): `src/roadmap/parse.py`, `tests/test_parse.py`
  - Functions (exact signatures):
    - `parse_ptbr_number(s: str) -> float` — accepts `"2,0"`, `"2"`, `" 1,5 "`, `"14"`; rejects `""`, `"1.5"`, `"abc"`, `"1,2,3"` with `ValueError`.
    - `parse_status(s: str) -> Status` — `"Feito"→"Done"`, `"A fazer"→"Planned"`, `"Não feito"→"Missed"` (compare with `strip()` and case-insensitive); any other value → `ValueError`.
    - `infer_dates(ddmm: list[str], start_year: int) -> list[datetime.date]` — the year starts at `start_year` and advances +1 whenever the month is **lower** than the previous row's month; an invalid date (e.g. `"31/02"`, `"1/1"`, `"aa/bb"`) → `ValueError` with the index. Strict format `^\d{2}/\d{2}$`.
    - `parse_sheets(raw: RawSheets, start_year: int) -> tuple[ParsedSheets, list[Issue]]` — never raises on bad data: each problem becomes an `Issue` and the row is dropped.
      - Q1 (schema): `cronograma_left[0] == ["Data","Dia","Curso"]`, `cronograma_right[0] == ["Horas","Status"]`, `modules[0][:4] == ["Módulo","Tema","Horas","Status"]`, `publico[0]` equal to the 15-column header from T3, and the 3 labels of `cronograma_totals`. If a tab's header fails, emit 1 Q1 `Issue` (tab = `"Cronograma"`, `"Spark & Databricks"` or `"Publico"`) and do not process that tab.
      - Alignment: pad `cronograma_left`/`cronograma_right` with `[]` to the same length; pad each row with `""` to the header width. Fully empty rows are ignored. Spreadsheet row number: `row = index + 4` for the Cronograma (index 0 is the header, on row 4), `row = index + 1` for Publico and modules.
      - Q2: unparseable date → Q2 Issue with row. Q3: unparseable hours or outside `0 ≤ h ≤ 12` → Q3. Q4: invalid status → Q4.
      - Publico: `publicar` = `strip().lower() == "sim"`; `ordem` int (invalid → Q5); `competencias`/`stack` = split on `;` with strip, no empties; empty strings → `None`; `horas_manual` with `parse_ptbr_number` (invalid → Q3); `status_manual` only `""` or `"Done"` (other → Q5); `tipo` outside the enum → Q5.
      - Issue messages may quote only values from Data, Curso, Horas, Status and the Publico columns (ADR-04).
  - follow: ADR-04, ADR-08, design "Quality" (year inference)
  - do not touch: `models.py` (if something is missing, stop and report)
  - done when: the tests cover each `parse_ptbr_number`/`parse_status`/`infer_dates` case listed above, the 12→01 rollover, and `parse_sheets` over `valid.json` → 0 issues, 10 Cronograma rows, 2 modules, 12 Publico rows, 2026/2027 dates as in EXPECTED.md; and a wrong header → 1 Q1 Issue — test: `pytest tests/test_parse.py -q`

- [x] **T5 Future-date and uniqueness/integrity validation (Q2, Q5, Q6)** — covers [R7, RNF-Q 2, 5, 6] — tier: standard — (depends on T4) — [parallel with T6, T7]
  - files (create): `src/roadmap/validate.py`, `tests/test_validate.py`
  - Functions:
    - `check_future_dates(rows: list[CronogramaRow], today: date) -> list[Issue]` — Q2 if `row.date > today + 1 day` and `status != "Planned"`.
    - `check_publico(rows: list[PublicoRow], case_ids: set[str]) -> list[Issue]` — tab `"Publico"`:
      - Q6: duplicate `(tipo, id)`; `id` outside `^[a-z0-9-]+$`; `cronograma_key` repeated across courses.
      - Q5, only for rows with `publicar=True`: empty `nome_en`; competencia/projeto without `descricao_en`; curso/projeto without a competency or with a competency that does not exist in the tab; projeto without `url` and without its `id` in `case_ids`; `url`/`credencial_url` not starting with `https://`; `status_manual="Done"` without `horas_manual`; modulo with a non-existent `pai` or an `id` outside `^{pai}-m\d+$`.
    - `check_modules_mapped(publico, modules) -> list[Issue]` — Q5 if a public modulo points to a number that does not exist in the modules tab.
  - follow: spec RNF-Q 5–6; ADR-03; ADR-05
  - do not touch: `parse.py`, `models.py`
  - done when: one test per rule (valid fixture + 1 mutation per case), and `valid.json` with `case_ids={"private-proj"}` → 0 issues — test: `pytest tests/test_validate.py -q`

- [x] **T6 Reconciliation (Q7) + K1 probe on the real data** — covers [RNF-Q 7, K1] — tier: strong — (depends on T4) — [parallel with T5, T7]
  - files: `src/roadmap/validate.py` (add `check_reconciliation(rows: list[CronogramaRow], totals: CronogramaTotals, tol: float = 0.1) -> list[Issue]`), `tests/test_reconciliation.py`
  - Initial rule: done = Σ Done, missed = Σ Missed, planned = Σ all. Run a local probe (temporary script outside the repo, reading the real spreadsheet with a local credential) to confirm the "Horas planejadas" formula (133.5 on 2026-11-27). If it does not match, adjust the rule and update `design.md` (Quality) and EXPECTED.md.
  - do not touch: real data in the repo
  - done when: test with the fixture (matches) and a mutation (0.2h difference → Q7 Issue); the real probe matches — test: `pytest tests/test_reconciliation.py -q`

- [x] **T7 Vanished-course detection (K3)** — covers [R7, K3] — tier: standard — (depends on T4) — [parallel with T5, T6]
  - files: `src/roadmap/validate.py` (add `check_vanished_courses(publico: list[PublicoRow], rows: list[CronogramaRow], previous: PublishedData | None) -> list[Issue]`), `tests/test_vanished.py`
  - Rule: for each public course with `cronograma_key` and without `status_manual`, if `previous` has that `id` with `hours_done > 0` and no Cronograma row has `course == cronograma_key` → Q5 Issue (tab `"Publico"`, the course's row, message `"course '<id>' had published hours but its cronograma_key matches no Cronograma row"`). With `previous=None` → never emits.
  - do not touch: `check_reconciliation`, `check_publico`
  - done when: 3 tests (previous None; course present; course vanished) — test: `pytest tests/test_vanished.py -q`

- [x] **T8 Transformation + calculations (allowlist, R1–R4)** — covers [R1, R2, R3, R4, R8] — tier: strong — (depends on T5, T6, T7)
  - files: `src/roadmap/transform.py`, `tests/test_transform.py`
  - `build_published(parsed: ParsedSheets, config: SiteConfig, case_ids: set[str], today: date, previous: PublishedData | None, min_weeks: int) -> PublishedData` following design "Calculation rules" and ADR-07/08 (including `data_updated_at`: compares with `previous` ignoring that field).
  - done when: the result over `valid.json` matches every item in EXPECTED.md; with `min_weeks=5`, `weekly == []`; two identical builds → identical `model_dump_json` — test: `pytest tests/test_transform.py -q`

- [x] **T9 Confidentiality (Q8)** — covers [R8, RNF-Q 8] — tier: strong — (depends on T2) — [parallel with T4–T8]
  - files: `src/roadmap/confidentiality.py`, `tests/test_confidentiality.py`
  - `load_terms(env_var: str = "FORBIDDEN_TERMS") -> list[str]`; `find_forbidden(texts: list[tuple[str, str]], terms: list[str]) -> list[Issue]` (location, text) — case-insensitive, accent-insensitive (NFKD), whole word; the message quotes only the location, **never** the term.
  - done when: tests with fictitious terms (`acme-corp`, `Cliente Fictício`) cover uppercase, accents, partial word (must not trigger) and the message without the term — test: `pytest tests/test_confidentiality.py -q`

- [x] **T10 Weekly SVG chart** — covers [R4, R9] — tier: standard — (depends on T8)
  - files (create): `src/roadmap/chart.py`, `tests/test_chart.py`
  - `render_weekly_svg(points: list[WeeklyPoint], width: int = 640, height: int = 200) -> str` — returns `""` if `points` is empty. Otherwise: `<svg viewBox="0 0 {width} {height}" role="img" aria-labelledby="chart-title">` with `<title id="chart-title">Cumulative study hours per week</title>`, one `<polyline>` (class `line`) of the points, one `<circle r="3">` per point, x-axis labels with `week_start` formatted as `"Dec 28"` (only the first and the last) and a y label with the final value (`"13.0 h"`). 32px margins. No inline color styles: use `stroke="currentColor"` (the theme comes from CSS). Deterministic output (coordinates with 1 decimal place).
  - follow: ADR-02
  - do not touch: `transform.py`
  - done when: tests: empty → `""`; the 4 points from EXPECTED.md → contains `<title`, 4 `<circle`, `"Dec 28"`, `"13.0 h"`, and two calls return the same string — test: `pytest tests/test_chart.py -q`

- [x] **T11 Templates, CSS and render** — covers [R1, R2, R3, R4, R5, R9] — tier: standard — (depends on T8, T10)
  - files (create): `src/roadmap/render.py`, `templates/base.html`, `templates/index.html`, `templates/case.html`, `templates/partials/{hero,competency_card,course_list,project_card,how_it_works}.html`, `static/style.css`, `tests/test_render.py`
  - `render_site(data: PublishedData, config: SiteConfig, content_dir: Path, out_dir: Path) -> list[Path]` — cleans and recreates `out_dir`; writes `index.html`, `cases/<id>.html` for each project with `case_path`, `style.css` (copy) and `.nojekyll` (empty). Jinja2 `Environment(loader=FileSystemLoader("templates"), autoescape=True, undefined=StrictUndefined, keep_trailing_newline=True)`. Markdown via `MarkdownIt("commonmark", {"html": False})`.
  - Content of `index.html` (order, ADR-06): hero (`<h1>` name, headline, summary, links, KPIs: "Hours completed", "% of plan", "Courses completed X/Y", "Studying since <Mon YYYY>") → chart (only if `weekly` is not empty) → `<section id="competencies">` with one card per competency (status as text + `<progress value max="100">` bar with `aria-label`; if `pct` is null, shows "Planned" without a bar; courses with modules in `<details>`; projects) → `<section id="courses">` (name, provider, status, `hours_done/hours_planned h`, "View credential" link if any) → `<section id="projects">` (title, description, stack as `<ul>`, "Repository" or "Read the case study" link) → `<section id="how-this-site-works">` (rendered `content/about.md` + text/list diagram "Google Sheets → validation → JSON → static site", `repo_url` link, "Data last updated: YYYY-MM-DD").
  - HTML: `<html lang="en">`, `<meta name="viewport" content="width=device-width, initial-scale=1">`, `<meta name="description">`, a single `<h1>`, no `<script>`, no external fonts.
  - CSS: mobile-first, `system-ui` font, max width 960px, `padding-inline: 16px`, nothing with a fixed width > 360px, AA contrast, `@media (prefers-color-scheme: dark)` with variables in `:root`.
  - follow: ADR-02, ADR-05, ADR-06, R9
  - do not touch: `transform.py`, `chart.py`
  - done when: tests render from the fixture's `PublishedData` (via `build_published`) and check: `index.html` without `<script`; contains "Data Platforms" and does not contain "Secret Competency", "Hidden Project" or "Gamma Course"; "View credential" appears once; `cases/private-proj.html` exists; "Interno X" appears in no file — test: `pytest tests/test_render.py -q`

- [x] **T12 Google Sheets extraction** — covers [R6, R8, ADR-04] — tier: standard — (depends on T2) — [parallel with T4–T11]
  - files (create): `src/roadmap/extract.py`, `tests/test_extract.py`
  - Constants: `RANGES = {"publico": "Publico!A1:O", "cronograma_totals": "Cronograma!A1:B3", "cronograma_left": "Cronograma!A4:C", "cronograma_right": "Cronograma!E4:F", "modules": "'Spark & Databricks'!A1:D"}`; `SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]`.
  - `fetch_raw(sheet_id: str, sa_info: dict) -> RawSheets` — `service_account.Credentials.from_service_account_info(sa_info, scopes=SCOPES)`; `build("sheets", "v4", credentials=..., cache_discovery=False)`; a single `values().batchGet(spreadsheetId=..., ranges=list(RANGES.values()), valueRenderOption="FORMATTED_VALUE")` call; maps `valueRanges[i].get("values", [])` in the order of `RANGES`. `load_sa_from_env(var="GOOGLE_SA_JSON") -> dict` (json.loads; missing → `RuntimeError("GOOGLE_SA_JSON not set")`). **Never** log `sa_info`, `sheet_id` or values.
  - `load_fixture(path: Path) -> RawSheets`.
  - Tests without network: mock `googleapiclient.discovery.build` with `unittest.mock` and check that `batchGet` gets exactly the 5 ranges, that no range contains Cronograma's `!D` or the modules' column E, and that `load_fixture(valid.json)` works.
  - do not touch: other modules
  - done when: — test: `pytest tests/test_extract.py -q`

- [x] **T13 CLI + snapshot + golden + determinism** — covers [R6, R7, ADR-07] — tier: standard — (depends on T8, T9, T11, T12)
  - files (create): `src/roadmap/cli.py`, `tests/test_cli.py`, `tests/fixtures/expected_published.json` (generated by the build itself over the fixture with `--today 2027-02-01` and **checked against EXPECTED.md** before saving)
  - `main(argv: list[str] | None = None) -> int` with argparse: `build --source {sheets,fixture} [--fixture PATH] [--config config/site.yaml] [--content content] --out dist [--snapshot data/published.json] [--today YYYY-MM-DD] [--forbidden-terms-file PATH]`.
  - Flow: load config → raw (sheets: `fetch_raw(os.environ["SHEET_ID"], load_sa_from_env())`; fixture: `load_fixture`) → `parse_sheets` → `previous` = snapshot if it exists → issues from T5/T6/T7 → if there are issues: print `issue.format()` to stderr, one per line, and return 1 → `build_published` → texts for Q8 (all string fields of the JSON + `.md` files from content + summary/headline) → terms (`--forbidden-terms-file`, otherwise `load_terms()`; with `--source sheets`, an empty list → stderr `"FORBIDDEN_TERMS not set"` and return 2) → if Q8 fails, return 1 → write the snapshot (`json.dumps(data.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, indent=2) + "\n"`, UTF-8, LF) → `render_site` → write a summary to `$GITHUB_STEP_SUMMARY` if it exists (counts only) → return 0. API/credential errors → return 2.
  - follow: ADR-04, ADR-07, design "Flow"
  - done when: tests: fixture → exit 0 and snapshot == `expected_published.json`; running twice → byte-for-byte identical `dist/` (hash of all files); mutation with hour "13,0" → exit 1 and stderr contains `[Q3]`; term `"Alpha"` in the terms file → exit 1 and stderr does not contain "Alpha" — test: `pytest -q` (full suite) and `ruff check .`

- [x] **T14 GitHub Actions workflows** — covers [R6, R7, ADR-01, ADR-04] — tier: standard — (depends on T13)
  - files (create): `.github/workflows/ci.yml`, `.github/workflows/publish.yml`
  - `ci.yml`: `on: [push, pull_request]`; ubuntu-latest; `actions/checkout@v4`, `actions/setup-python@v5` (3.12, pip cache); `pip install -e ".[dev]"`; `ruff check .`; `pytest -q`; `roadmap build --source fixture --fixture tests/fixtures/valid.json --content tests/fixtures/content --out dist --today 2027-02-01`. No secrets.
  - `publish.yml`: `on: schedule: [{cron: "0 9 * * *"}]` + `workflow_dispatch`; `permissions: {contents: write, pages: write, id-token: write}`; `concurrency: {group: publish, cancel-in-progress: false}`. Job `build`: checkout, setup-python, `pip install .`, step `roadmap build --source sheets --out dist --snapshot data/published.json` with `env: {GOOGLE_SA_JSON: ${{ secrets.GOOGLE_SA_JSON }}, SHEET_ID: ${{ secrets.SHEET_ID }}, FORBIDDEN_TERMS: ${{ secrets.FORBIDDEN_TERMS }}}`; commit step: `git diff --quiet data/published.json || (git config user.name "github-actions[bot]" && git config user.email "41898282+github-actions[bot]@users.noreply.github.com" && git add data/published.json && git commit -m "data: snapshot $(date -u +%F)" && git push)`; `actions/upload-pages-artifact@v3` with `path: dist`. Job `deploy` (needs build, `environment: github-pages`): `actions/deploy-pages@v4`.
  - do not touch: Python code
  - done when: `python -c "import yaml;[yaml.safe_load(open(f)) for f in ['.github/workflows/ci.yml','.github/workflows/publish.yml']]"` passes and no `echo` prints secrets — test: diff review in the main session

- [x] **T15 Docs and content** — covers [R5, K2, K6] — tier: light — (depends on T1) — [parallel with T2–T14]
  - files: `README.md` (what it is, Mermaid diagram copied from the design, how to run locally with the fixture, secrets setup, K2 note about the cron disabled after 60 days), `content/about.md` (English draft, 2 paragraphs, marked `<!-- TODO Lucas: review -->`), `docs/publico-template.csv` (only the 15-column header from T3 + 1 example row per `tipo`, fictitious data), `content/cases/job-search-agent.md` (skeleton with `## Problem`, `## Architecture`, `## Stack`, `## Results` and `TODO`).
  - do not touch: `src/`, `tests/`
  - done when: the files exist and the CSV has 15 columns in every row — test: `python -c "import csv;r=list(csv.reader(open('docs/publico-template.csv',encoding='utf-8')));assert all(len(x)==15 for x in r)"`

- [x] **T16 Manual setup (Lucas)** — covers [R6, R8, K6, K7] — tier: manual (Lucas) — (depends on T14, T15)
  - Create the Google Cloud project, enable the Sheets API, create the service account with no roles and generate the JSON key. Share the spreadsheet with the SA's email as **Viewer**.
  - Create the public GitHub repo and set the secrets `GOOGLE_SA_JSON`, `SHEET_ID`, `FORBIDDEN_TERMS`. In Settings → Pages, choose Source = GitHub Actions.
  - Create the `Publico` tab from `docs/publico-template.csv`, with the real rows (FDE with `status_manual=Done`, Spark & Databricks with the modules) and English texts.
  - Fill in the TODOs in `config/site.yaml`, `content/about.md` and `content/cases/job-search-agent.md`.
  - done when: a manual `Run workflow` of `publish.yml` finishes green

- [x] **T17 First real publication + acceptance** — covers [R1–R9, metrics] — tier: strong — (depends on T16)
  - Run the workflow, open the site on a phone (360px) and on desktop, run Lighthouse mobile (≥ 90 in Performance and Accessibility) and check on the published site that there is no "Observação", "Entrevistas", DevSpeak or bootcamps. Run the workflow again without changing the spreadsheet → no new commit (idempotency). Break an hour value on purpose in a test copy → failure email. Review the English with Lucas.
  - done when: checklist above ok; link ready for the CV/LinkedIn

## Post-launch changes (2026-11-27)

Requested by Lucas after T17. Implemented in the main session (tier: standard/strong) and recorded here to keep spec → design → task → test traceability.

- [x] **T18 Case study without the job platform and with a generic filter** — covers [R2, R8] — tier: light
  - files: `content/cases/job-search-agent.md` (renamed from another slug), `Publico` tab (project id), `tests/test_content.py`
  - done when: no case study mentions job platforms in the text or in the slug — test: `pytest tests/test_content.py`
- [x] **T19 Competency counts a project and a started course as progress** — covers [R1] — tier: standard — follow: ADR-10
  - files: `src/roadmap/transform.py` (`_competency_status`), `templates/partials/competency_card.html`, fixtures `EXPECTED.md`/`expected_published.json`
  - done when: rule table covered — test: `pytest tests/test_transform.py -k competency`
- [x] **T20 Manual Done/In progress courses with `done/total` hours** — covers [R3, R4] — tier: strong — follow: ADR-10
  - files: `src/roadmap/models.py`, `parse.py`, `validate.py`, `transform.py`, `templates/partials/course_list.html`; `Publico` tab (rows `aide` and `forward-deployed-engineer`)
  - done when: accepted/rejected formats and validation rules tested — test: `pytest tests/test_parse.py -k horas_manual tests/test_validate.py -k manual`
- [x] **T21 Configurable start date** — covers [R4] — tier: light — follow: ADR-10
  - files: `src/roadmap/config.py` (`studying_since`), `config/site.yaml` (`2026-09-01`), `transform.py`
  - done when: override and fallback tested — test: `pytest tests/test_transform.py -k studying_since`
- [x] **T22 SDD mentioned in the projects, and modules off the site** — covers [R1, R2, R5] — tier: light
  - files: `content/about.md`, case study, descriptions in the `Publico` tab, `config/site.yaml` (`platform`); Spark & Databricks modules with `publicar=não`
  - done when: green publication and live-site audit with no issues — test: `roadmap audit-live`
- [x] **T23 Language line at the top** — covers [R9, R8] — tier: light — follow: ADR-11
  - files: `src/roadmap/config.py` (`languages: list[str] = []`), `config/site.yaml`, `templates/partials/hero.html`, `static/style.css`, `tests/test_render.py`
  - do not touch: `Publico` tab, `config/guardrails.yaml` (the school's name stays blocked)
  - done when: the line appears in the hero when configured and disappears when empty — test: `pytest tests/test_render.py -k languages`
- [x] **T24 The site's own tests and evals visible** — covers [R2, R5] — tier: light
  - files: `content/about.md` (paragraph about tests and evals; ADR/task counts without numbers that go stale), `roadmap-site` description in the `Publico` tab
  - do not touch: `src/`, `evals/`
  - done when: the project card and the "How this site works" section mention the leak eval suite and the automated tests — test: `roadmap audit-live` with no issues and a visual check on the site
- [x] **T25 Architecture diagrams on the site** — covers [R5, R2, R8] — tier: standard — follow: ADR-12, ADR-09
  - files: `diagrams/roadmap-site.architecture.json`, `diagrams/job-search-agent.architecture.json` (Archify sources, English), `static/diagrams/*.svg` (export), `src/roadmap/render.py` (copies the SVGs), `src/roadmap/leakscan.py` (scans `.svg`, blocks script/foreignObject/on*), `config/guardrails.yaml` and fixture (`.svg` allowed), `templates/partials/how_it_works.html`, `templates/case.html`, `static/style.css`, tests in `tests/test_leakscan.py`, `tests/test_render.py`, `tests/test_content.py`
  - do not touch: the job agent's private repo (the original diagram stays there, intact)
  - done when: build and audit green, SVGs without script and without the job platform — test: `pytest tests/test_leakscan.py tests/test_render.py tests/test_content.py`
- [x] **T26 Diagram after the text** — covers [R5, R2] — tier: light — follow: ADR-12
  - files: `templates/partials/how_it_works.html`, `templates/case.html`, `tests/test_render.py`
  - done when: on both pages the figure comes after the explanatory text — test: `pytest tests/test_render.py -k diagram`
- [x] **T27 Language line marker** — covers [R5] — tier: light — follow: ADR-11
  - files: `static/style.css` (`\25CF` escape for the marker), `tests/test_content.py`
  - done when: the marker before "English: B2" shows as ● and CSS/templates have no control characters — test: `pytest tests/test_content.py -k control`
- [x] **T28 Eval count in the diagram** — covers [R5, R8] — tier: light — follow: ADR-12, ADR-09
  - files: `diagrams/roadmap-site.architecture.json`, `static/diagrams/roadmap-site.svg` (re-export), `tests/test_leak_evals.py`
  - done when: the diagram cites the same number of cases as the suite (68) and a test prevents divergence — test: `pytest tests/test_leak_evals.py -k counts`
- [x] **T29 Agent case and diagram follow the hosted app (2026-12-01)** — covers [R5, R8] — tier: light — follow: ADR-12
  - files: `diagrams/job-search-agent.architecture.json` (public view: sign-in gate, hosted web app, single SQLite in a bucket, scheduled collector, PC worker for applications and scoring, public demo; no job platform, no counts), `static/diagrams/job-search-agent.svg` (dark export), `content/cases/job-search-agent.md` and `.pt.md` ("Interfaces" and "Where" lines)
  - do not touch: the job agent's private diagram (its source of truth, updated separately in that repo)
  - done when: Archify `finalize` passes all gates and the content and leak tests are green — test: `pytest tests/test_content.py tests/test_render.py tests/test_leakscan.py`
