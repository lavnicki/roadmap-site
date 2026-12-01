# Evidence and derived numbers —Tasks

> Status: Phase 4, 2026-11-30, awaiting owner approval. Spec: `spec.md` (R1–R9). Design: `design.md`
> (ADR-22..27). One task per PR-sized step, with tests. Every task: `pytest -q` and `ruff check .` green;
> EN and PT updated together; no hand-written counts in any text (ADR-25).

## Dependency graph

```
T14a (sheet column R, owner) ─► T1 ─► T2 ─────────────────────┐
T3 ───────────────────────────────────────────────────────────┤
T4 ─► T5 (agent snapshot)                                     ├─► T8 ─► T9 ─► T10 ─► T11 ─► T14b (sheet texts) ─► T12
T6 ───────────────────────────────────────────────────────────┤
T7 ───────────────────────────────────────────────────────────┘
T13 (diagram, owner, optional) — any time after T9
```

## Tasks

- [x] **T14a Sheet: column R `tipo_competencia` (owner, manual)** — covers [R3] — tier: manual (owner)
  - In `Publico`, header R1 = `tipo_competencia`. `data-platform-engineering` → `experience`;
    `ai-data-engineering` → `learning`; every other row empty. Safe before T1: current code reads `A1:Q`.
  - done when: the owner confirms; the next daily publish is still green.

- [x] **T1 Competency kind in extract, parse, models, validation** — covers [R3] — tier: standard — follow: ADR-22 — (depends on T14a)
  - files: `src/roadmap/extract.py` (`Publico!A1:R`), `src/roadmap/parse.py` (append `tipo_competencia` to
    `PUBLICO_HEADER`; accept the previous 17-col header and the 15-col one as legacy), `src/roadmap/models.py`
    (`PublicoRow.tipo_competencia: Literal["experience", "learning"] | None = None`), `src/roadmap/validate.py`
    (`check_publico`), `tests/fixtures/valid.json` + `tests/fixtures/expected_published.json` + EXPECTED.md,
    `tests/test_parse.py`, `tests/test_validate.py`, `docs/publico-template.csv`.
  - parse: any value other than `""`, `experience`, `learning` → `Issue(rule="Q5", message="invalid
    tipo_competencia '<v>'")`, row dropped (same pattern as `status_manual`).
  - validate (Q5): published `competencia` with no kind → `"competencia '<id>' needs tipo_competencia
    (experience or learning)"`; non-`competencia` row with a kind → `"<tipo> '<id>' must leave
    tipo_competencia empty"`.
  - do not touch: transform, templates, other ranges.
  - done when: tests cover both valid kinds, invalid value, missing on published competency, set on a course
    — test: `pytest tests/test_parse.py tests/test_validate.py -q`

- [x] **T2 Kind in the snapshot and the competency card** — covers [R3] — tier: standard — follow: ADR-22 — (depends on T1)
  - files: `src/roadmap/models.py` (`Competency.kind: Literal["experience", "learning"]`),
    `src/roadmap/transform.py` (`kind` from the row; `pct=None` when `experience`),
    `templates/partials/competency_card.html`, `config/strings.yaml`, `static/style.css` (only if needed),
    `tests/test_transform.py`, `tests/test_render.py`, fixtures.
  - strings (EN/PT): `competency.kind.experience` = "Production experience · deepening" / "Experiência em
    produção · aprofundando"; `competency.kind.learning` = "Ongoing study" / "Estudo contínuo";
    `competency.deepening_heading` = "deepening" / "aprofundamento".
  - card: the status pill shows the kind label. `experience`: no `.meter`, no `<progress>`, no hours line;
    courses listed under the `deepening` heading with `status` and `hours_done/hours_planned h` each.
    `learning`: as today (meter and percentage when `pct` is not None).
  - done when: a rendered `experience` card has no `%`, no `<progress>`, no `meter`; a `learning` card keeps
    them; both languages — test: `pytest tests/test_transform.py tests/test_render.py -q`

- [x] **T3 Placeholders and the hand-written-count rule** — covers [R9, R6, R7] — tier: strong — follow: ADR-25 — [parallel with T1, T4, T6, T7]
  - files: `src/roadmap/placeholders.py` (new), `src/roadmap/validate.py`, `src/roadmap/render.py`,
    `tests/test_placeholders.py` (new), `tests/test_content.py`, `tests/test_leak_evals.py`.
  - API: `KEYS: frozenset[str]` (the 14 keys in design "Placeholder keys");
    `fill(text: str, values: Mapping[str, str]) -> str` replaces `{key}`; a `{word}` whose word is not in
    `KEYS` raises `PlaceholderError(key)`; a key in `KEYS` missing from `values` raises too.
    `HANDWRITTEN_COUNT: re.Pattern` = the ADR-25 pattern; `find_handwritten_counts(text) -> list[str]`.
  - validate: `check_handwritten_counts(rows)` → Q5 on published `nome_en/descricao_en/nome_pt/descricao_pt`.
  - render: apply `fill` to project titles/descriptions, `about*.md` and case `*.md` text before Markdown,
    per language (the values map is built by the caller; T8 wires it).
  - tests: replace `test_about_texts_quote_the_suite_size` with "about texts use `{leak_cases}`"; new lint test
    over `content/**/*.md`, `config/strings.yaml`, `config/site.yaml` (fails today on `about.md`; T9 fixes it,
    so mark it `xfail(strict=True)` until T9 and remove the mark there). Keep
    `test_published_case_counts_match_the_suite` for the diagram.
  - do not touch: leak scanner rules, guardrails.
  - done when: known, unknown and missing keys covered; lint catches `more than 200 automated tests`,
    `Around 490 automated tests`, `9 specs`, `81 casos` and passes `{site_tests} tests`
    — test: `pytest tests/test_placeholders.py tests/test_validate.py -q`

- [x] **T4 Derived delivery metrics** — covers [R4, R6, R7] — tier: standard — follow: ADR-23, ADR-24 — [parallel with T1, T3, T6, T7]
  - files: `src/roadmap/metrics.py` (new), `src/roadmap/models.py` (`Delivery`, `AgentMetrics`),
    `tests/test_metrics.py` (new), `data/agent_metrics.json` (placeholder created in T5, tests use a fixture).
  - functions: `count_collected_tests(root: Path, run=subprocess.run) -> int` (runs
    `[sys.executable, "-m", "pytest", "--collect-only", "-q"]` in `root`; accepts `N tests collected` or sums
    `^\S+\.py: (\d+)$`; raises `MetricsError` otherwise); `leak_eval_scores(cases_path) -> (n, precision,
    recall)` reusing `roadmap.evals`; `count_tasks_since_launch(specs_dir) -> int` (lines `^- \[x\] \*{0,2}T\d+`
    in every `specs/*/tasks.md`; in `specs/roadmap-site/tasks.md` only after `## Post-launch changes`);
    `load_agent_metrics(path) -> AgentMetrics` (strict, `extra="forbid"`); `build_delivery(...) -> Delivery`.
  - tests: fake `run` outputs (both formats, garbage → error), a temp `specs/` tree, extra field in the agent
    JSON rejected. Real repo today: `count_tasks_since_launch(Path("specs")) == 29`.
  - do not touch: cli, templates, workflows.
  - done when — test: `pytest tests/test_metrics.py -q`

- [x] **T5 `roadmap agent-metrics` and the first snapshot** — covers [R4, R8] — tier: standard — follow: ADR-24 — (depends on T4)
  - files: `src/roadmap/cli.py` (subcommand `agent-metrics --repo PATH [--python PATH] --out
    data/agent_metrics.json`), `src/roadmap/metrics.py` (`collect_agent_metrics(repo, python) ->
    AgentMetrics`), `tests/test_metrics.py`, `data/agent_metrics.json`.
  - counts: tests via `count_collected_tests(repo, ...)` with the agent's interpreter (default
    `<repo>/.venv/Scripts/python.exe` on Windows, `<repo>/.venv/bin/python` elsewhere); eval cases =
    `sum(len(yaml["cases"]))` over `evals/*_cases.yaml`; specs = dirs in `docs/specs/`; ADRs = `docs/adr/*.md`;
    `source_commit` = `git -C repo rev-parse --short HEAD`; `generated_at` = today.
  - output: only the six fields. Run it once against `../<agent checkout>` (main session, local).
  - do not touch: the agent repo (read-only).
  - done when: a temp fake repo gives exact counts; the real snapshot is written and passes `roadmap
    audit-repo` — test: `pytest tests/test_metrics.py -k agent -q`

- [x] **T6 Operations from the Actions API and schema v2** — covers [R4, R7] — tier: strong — follow: ADR-26, ADR-07 — [parallel with T1, T3, T4, T7]
  - files: `src/roadmap/metrics.py` (`fetch_operations(repo, token, opener=urllib.request.urlopen) ->
    Operations`), `src/roadmap/models.py` (`Operations`; `PublishedData.schema_version: Literal[2] = 2`;
    `delivery: Delivery`; `operations: Operations | None`), `src/roadmap/transform.py` (ADR-07 comparison
    excludes `operations` too), `.github/workflows/publish.yml` (build job `actions: read`;
    `pip install -e ".[dev]"`; `GITHUB_TOKEN: ${{ github.token }}` in the build step env), tests.
  - API: `GET /repos/{repo}/actions/workflows/publish.yml/runs?status=success&per_page=1` → `total_count`;
    oldest = same with `&page={total_count}` → `created_at` date. Timeout 10 s.
  - fallback: any exception → previous snapshot's `operations` + warning `"operations: GitHub API
    unavailable, kept previous values"` in the job summary; no previous → `None` (KPIs hidden).
  - do not touch: leak scanner, audit workflow, other permissions.
  - done when: fake opener covers success, HTTP error, timeout; changing only `operations` keeps
    `data_updated_at`; a v1 snapshot is ignored with the existing warning — test: `pytest tests/test_metrics.py
    tests/test_transform.py -q`

- [x] **T7 Headline, subtitle, chips, title and Open Graph** — covers [R1, R2, R5] — tier: standard — [parallel with T1, T3, T4, T6]
  - files: `src/roadmap/config.py` (`subtitle: str` on `SiteConfig` and `SiteConfigPt`; validator: headline
    and subtitle must not contain `→`), `config/site.yaml`, `tests/fixtures/site.yaml`,
    `templates/base.html`, `templates/index.html`, `templates/partials/hero.html`, `src/roadmap/render.py`
    (`_profile` returns `subtitle`), `tests/test_render.py`, `tests/test_config.py`.
  - `config/site.yaml`: `headline: "Senior Data Engineer"`; `subtitle: "Data platforms & infrastructure"`
    (PT `"Plataformas de dados e infraestrutura"`); `summary` (EN/PT) rewritten per R1, no employer, no
    "AI Data Engineer"; `platform: [AWS, Databricks, Spark, Terraform, CI/CD (GitHub Actions), Data quality
    gates, Spec-driven development, LLMs, Evals & guardrails]`.
  - `<title>`: `{name} – {headline} · {subtitle}`; `data-title-pt` likewise. Add `og:title`,
    `og:description` (= summary), `og:type=website`, `og:url=base_url` (index) / `base_url + case path`.
  - tests (acceptance R1, R5): in `dist/index.html` head and `<header class="hero">`, no `AI Data Engineer`,
    no `→`, no published course name; `og:*` present in both pages.
  - do not touch: CSP, `lang.js`, leak scanner.
  - done when — test: `pytest tests/test_render.py tests/test_config.py -q`

- [x] **T8 Delivery KPIs on top, study numbers in the courses section** — covers [R4, R5, R9] — tier: standard — follow: ADR-23, ADR-26 — (depends on T2, T3, T4, T6, T7)
  - files: `src/roadmap/cli.py` (build: compute `Delivery` and `Operations`, build the placeholder values map
    per language with `fmt_*`, pass it to render; fixture source may pass `--site-tests N` and
    `--no-operations`, rejected with `--source sheets`), `templates/partials/hero.html`,
    `templates/partials/page_index.html`, `templates/partials/course_list.html`, `config/strings.yaml`,
    `tests/test_cli.py`, `tests/test_render.py`, golden fixtures.
  - hero KPIs, in order: `projects_published`, `tests_total`, `eval_cases_total`, `deploys_succeeded`,
    `days_in_operation` (last two hidden when `operations` is None). `% of plan` removed from the page.
  - courses section: a small line with hours completed and "Studying since", then the list (every published
    course, own hours and status), then the weekly chart (moved from its own section).
  - do not touch: transform rules (except wiring), leak scanner.
  - done when: golden build passes; no `plan_completion` in `dist/`; KPIs equal the `Delivery` values
    — test: `pytest -q`

- [x] **T9 "How this site works" by operational guarantees + footer** — covers [R7, R9] — tier: strong — follow: ADR-25, ADR-27 — (depends on T8)
  - files: `content/about.md`, `content/about.pt.md`, `templates/partials/how_it_works.html`,
    `templates/base.html` (footer), `config/strings.yaml`, `tests/test_render.py`, `tests/test_content.py`
    (drop the `xfail` from T3).
  - about: seven `###` sections in this order: Least privilege; Gates before release; Fail-closed deploy &
    rollback; Post-deploy audit; Testing the guardrail (`{leak_cases}` cases, measured `{leak_precision}`
    precision and `{leak_recall}` recall); Change management (acceptance criterion → ADR → task → code →
    test; `{tasks_since_launch}` tasks delivered since launch); Observability (footer). PT mirrors EN. No
    employer, no client, no private vocabulary.
  - template: the six steps become one short line (`provision → extract → validate → transform → guard →
    serve`); about text; diagram last. Remove `how.last_run`.
  - footer (ADR-27): `footer.deployed` "deployed {date}" / "deploy em {date}" and `footer.data_updated`.
  - done when: section order asserted in both languages; lint test passes without `xfail`; leak scan clean
    — test: `pytest -q && roadmap build --source fixture ... --out dist`

- [x] **T10 Agent case: "How it runs", derived numbers, generic sources** — covers [R6, R8, R9] — tier: strong — (depends on T5, T9)
  - files: `content/cases/job-search-agent.md`, `content/cases/job-search-agent.pt.md`, `tests/test_content.py`.
  - add `## How it runs` / `## Como roda` before `## Stack`: collection from open sources runs as a scheduled
    cloud job, keyless; triage and every external action run locally; gates before any external action
    (fail-closed company filter, re-check on the live page, explicit human confirmation, dry-run default);
    on failure the posting waits for review and nothing is sent.
  - replace hand-written numbers with `{agent_tests}`, `{agent_eval_cases}`, `{agent_specs}`, `{agent_adrs}`.
  - make "Collection" generic: no job board, API or ATS vendor names.
  - test: widen `test_cases_do_not_name_job_platforms` to a list (`linkedin`, `himalayas`, `jobicy`,
    `greenhouse`, `lever`, `ashby`, `indeed`, `glassdoor`, `gupy`).
  - done when — test: `pytest tests/test_content.py -q`

- [x] **T11 Docs** — covers [R1–R9] — tier: light — (depends on T10)
  - files: `README.md` (first line: summary; new column R; `agent-metrics`; placeholders; publish
    installs dev deps; `actions: read`), `docs/publico-template.csv` (18 columns), this file (tick tasks).
  - done when: the README has no hand-written count — test: `pytest tests/test_content.py -q`

- [x] **T14b Sheet texts (owner, manual)** — covers [R6] — tier: manual (owner) — (before or with the T8–T10 merge)
  - `roadmap-site` row: `ordem` 1; `nome_en` `Portfolio Site — gated, fail-closed data pipeline`;
    `descricao_en` per CR-6 ending with `{site_tests} tests · {leak_cases}-case labeled eval suite for the
    leak scanner`; PT columns P/Q likewise. `job-search-agent` row: `ordem` 2; one added sentence on
    operation. Exact texts are delivered in the diff review.
  - done when: a local build against the sheet passes Q5.
  - status (2026-11-30): `ordem`, both titles and the agent's sentence are in the sheet; the site's
    `descricao_en`/`descricao_pt` with placeholders go in right after the merge, because the code on
    `main` would publish `{site_tests}` as raw text.

- [x] **T12 Acceptance and public text diff** — covers [all, success metric] — tier: strong (main session)
  - run the full suite; build with the fixture and with the real sheet (local, impersonation); show the
    owner the EN/PT diff of every public text (`dist/` before vs after, text only) before merging.
  - after deploy: check the success metric on the live site in both languages; `roadmap audit-live`.

- [x] **T13 Diagram emphasis on gates and rollback (owner, optional)** — covers [R7] — tier: manual (owner: Archify) — follow: ADR-12
  - edit `diagrams/roadmap-site.architecture.json` (gate nodes, "previous version stays live" note),
    re-export the dark and light SVGs; `test_published_case_counts_match_the_suite` must stay green.

## Implementation notes (2026-11-30)

- T3: the lint matches plural nouns only (`tests`, not `test`), after "Python 3.12 test suite" was a
  false positive; ADR-25 updated.
- T6: `GITHUB_TOKEN` is also a runtime literal of the leak scan, so the token can never be published.
- T8: fixture builds take fixed metric sources (`tests/fixtures/agent_metrics.json`, `specs/`,
  `leak_cases.yaml`) and `--site-tests`, so the golden snapshot does not move with the real repo;
  `--site-tests` is rejected for sheet builds.
- T10: "How it runs" follows the agent's ADR-0014/0016/0017/0021 (cloud collects and filters only;
  scoring and actions are local).

## Acceptance (2026-11-30)

PR #10 merged; manual publish and the post-publish audit succeeded. Live site, both languages:
title and header without `AI Data Engineer` or an arrow; KPIs 2 projects, 1,126 tests, 218 eval
cases, 16 deploys, 3 days; experience card without percentage or bar; no unfilled placeholder; site
project first; footer with deploy and data dates; the seven guarantees in order; agent case with
"How it runs" and derived numbers. The v1 snapshot was ignored once, as planned.

## Count per tier

strong 4 (T3, T6, T9, T10) + T12 in the main session · standard 6 (T1, T2, T4, T5, T7, T8) · light 1 (T11)
· manual owner 3 (T14a, T14b, T13).

## Revision 2026-12-01

- [x] **T15 Neutral wording in specs and repo docs** — covers [R9, NFR Confidentiality] — tier: light
  - files: `specs/data-platform-positioning/` renamed to `specs/derived-numbers/` (references in `README.md`
    and `tests/` updated); personas and goals in `specs/*/spec.md` and `design.md` describe readers
    generically (visitor, technical reader); the problem statements state facts about the site only.
  - do not touch: code, templates, the published content, the sheet.
  - done when: no spec path or persona references a removed name and the suite is green — test: `pytest`,
    `ruff check .`, `ruff format --check .`
