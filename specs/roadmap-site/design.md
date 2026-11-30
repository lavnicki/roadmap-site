# roadmap-site — Design

> Status: Phase 3, 2026-11-27. Implements `spec.md` (R1–R9, RNF-Q 1–8).
> Site content in English. Sheet, tab, column and status names stay in Portuguese (they are the literal values read from the spreadsheet).

## Overview

A batch Python pipeline reads the private spreadsheet (read-only, and only the allowed columns), validates it, applies the allowlist from the `Publico` tab, generates a published JSON and renders a static site with Jinja2. The pipeline runs on GitHub Actions (daily cron + manual trigger) and publishes to GitHub Pages. If any validation fails, nothing is published and GitHub sends the failure email.

```mermaid
flowchart LR
    subgraph Google["Google Sheets (private)"]
        P[Publico tab<br/>allowlist + EN texts]
        C[Cronograma<br/>A1:B3, A4:C, E4:F]
        S[Spark & Databricks<br/>A:D]
    end
    subgraph GHA["GitHub Actions (cron 1x/day + manual)"]
        X[extract<br/>read-only SA, keyless OIDC] --> PA[parse<br/>pt-BR, dates, status]
        PA --> V{validate<br/>RNF-Q 1-7}
        V -- failed --> F[job fails<br/>GitHub email<br/>tab/row/rule]
        V -- ok --> T[transform<br/>allowlist + aggregates]
        T --> K{confidentiality<br/>RNF-Q 8}
        K -- failed --> F
        K -- ok --> J[data/published.json]
        J --> R[render<br/>Jinja2 + SVG]
    end
    P & C & S --> X
    MD[content/*.md<br/>cases, about] --> K
    J -- commit if changed --> REPO[(public repo<br/>versioned snapshot)]
    R --> PAGES[GitHub Pages<br/>user.github.io/roadmap-site]
```

## Components

Repository structure (public):

```
roadmap-site/
├── pyproject.toml                 # Python 3.12; deps: google-api-python-client, google-auth,
│                                  # pydantic>=2, jinja2, markdown-it-py, pyyaml; dev: pytest, ruff
├── config/site.yaml               # profile (name, title, summary, links), start_year, chart_min_weeks,
│                                  # base_url, repo_url. No secrets.
├── src/roadmap/
│   ├── extract.py                 # reads the allowed spreadsheet ranges → RawSheets (in memory)
│   ├── parse.py                   # pt-BR numbers, dd/mm dates + year inference, status
│   ├── models.py                  # pydantic models (raw, parsed, published)
│   ├── config.py                  # SiteConfig + load_config (config/site.yaml)
│   ├── validate.py                # RNF-Q 1–7 → list[Issue]
│   ├── transform.py               # allowlist + R1, R3, R4 calculations → PublishedData
│   ├── confidentiality.py         # RNF-Q 8: forbidden terms in the content to publish
│   ├── chart.py                   # SVG of cumulative hours per week (R4)
│   ├── render.py                  # Jinja2 → dist/
│   └── cli.py                     # `roadmap build` (entrypoint)
├── templates/                     # base.html, index.html, case.html, partials/*.html
├── static/style.css               # custom CSS, no framework, mobile-first
├── content/
│   ├── about.md                   # text of the "How this site works" section (R5)
│   └── cases/<project_id>.md      # private project case studies (R2, ADR-05)
├── data/published.json            # published snapshot (committed by the bot, ADR-07)
├── tests/
│   ├── fixtures/                  # SYNTHETIC spreadsheets (never real data)
│   └── test_*.py
└── .github/workflows/
    ├── ci.yml                     # push/PR: ruff + pytest + build with fixture
    └── publish.yml                # cron + workflow_dispatch: real build + deploy
```

CLI:

```
roadmap build --source sheets|fixture [--fixture PATH] --out dist/ [--snapshot data/published.json]
```
Exit code: `0` = published/generated; `1` = validation or confidentiality failure (stderr lists the `Issue`s); `2` = infrastructure error (API, credential).

## Data model

### Extraction (minimization at the source, ADR-04)
Read with `spreadsheets.values.batchGet`, scope `https://www.googleapis.com/auth/spreadsheets.readonly`, **only these ranges**:

| Range | Content |
|---|---|
| `Publico!A1:O` | full allowlist (curated tab, all public by definition) |
| `Cronograma!A1:B3` | totals (A=label, B=value): "Horas planejadas", "Horas concluídas", "Horas não feitas" |
| `Cronograma!A4:C` | header `Data, Dia, Curso` + data (spreadsheet row = index + 4) |
| `Cronograma!E4:F` | header `Horas, Status` + data, aligned by index with `A4:C` |
| `'Spark & Databricks'!A1:D` | `Módulo, Tema, Horas, Status` (column E `Observação` is **never read**) |

Column `Cronograma!D` (`Atividade`) and the `Entrevistas` tab are never read. The data ranges start at the header (always filled), because the API omits empty rows at the end of a range; the shorter side is padded with empty rows. This way, what must not leak never even reaches the runner.

### `Publico` tab (new, created by Lucas): long format, one row per entity

Header on row 1, exactly in this order:

| Col | Name | Type | Required for | Description |
|---|---|---|---|---|
| A | `tipo` | enum | all | `competencia`, `curso`, `projeto`, `modulo` |
| B | `id` | slug `[a-z0-9-]+` | all | unique within the same `tipo` (RNF-Q 6) |
| C | `publicar` | `sim`/`não` | all | any value ≠ `sim` (ignoring case and spaces) = not published (R8) |
| D | `ordem` | integer | all | display order (ascending) |
| E | `nome_en` | text | all | English name |
| F | `descricao_en` | text | competencia, projeto | 1–2 sentences in English |
| G | `competencias` | ids separated by `;` | curso, projeto | linked competency(ies) |
| H | `provedor` | text | curso | e.g. "Data Engineering Academy" |
| I | `cronograma_key` | text | curso (optional) | **exact** value of the `Cronograma`'s `Curso` column (ADR-03) |
| J | `url` | https URL | projeto (public) | repository link; empty = private project → requires `content/cases/<id>.md` |
| K | `credencial_url` | https URL | curso (optional) | "View credential" link (R3) |
| L | `stack` | list separated by `;` | projeto | e.g. `Python;Airflow;Postgres` |
| M | `pai` | course id | modulo | course the module belongs to |
| N | `status_manual` | `Done`, `In progress` or empty | curso (optional) | for a course tracked outside the `Cronograma`; forces the status. Without hours, the course appears without hours |
| O | `horas_manual` | pt-BR number, or `done/total` | curso with `status_manual` (optional) | Done: total workload (`70`). In progress: `105/384` (done/total); a number alone is invalid |

For `tipo=modulo`, `id` must be `<pai>-m<N>`, where `N` is the module number in the `Módulo` column of the `Spark & Databricks` tab. That is how the status is linked.

### Published model (`data/published.json`, pydantic `PublishedData`)

```jsonc
{
  "schema_version": 1,
  "data_updated_at": "2026-11-27",          // ADR-07
  "profile": { "name", "headline", "summary", "links": [{ "label", "url" }] },   // from config/site.yaml
  "kpis": {
    "hours_done": 14.0, "hours_planned_total": 120.0, "pct_plan": 11.7,
    "courses_done": 1, "courses_total": 2, "study_start": "2026-11-17"
  },
  "competencies": [{
    "id", "name", "description", "order",
    "status": "Not started|In progress|Done|Planned",
    "pct": 37.5 | null, "hours_done", "hours_planned",
    "courses": ["<course id>"], "projects": ["<project id>"]
  }],
  "courses": [{
    "id", "name", "provider", "competencies": [...], "status": "Planned|In progress|Done",
    "hours_done", "hours_planned", "credential_url": null,
    "modules": [{ "id", "name", "status": "Done|Planned" }]
  }],
  "projects": [{ "id", "title", "description", "stack": [...], "competencies": [...],
                 "repo_url": null, "case_path": "cases/<id>.html" | null }],
  "weekly": [{ "week_start": "2026-11-16", "hours_done_cum": 4.0 }]   // empty if < chart_min_weeks
}
```
Deterministic serialization: `json.dumps(..., sort_keys=True, ensure_ascii=False, indent=2)`, lists sorted by (`order`, `id`), floats rounded to 1 decimal place.

### Calculation rules (ADR-08)
- **Status:** `Feito → Done`, `A fazer → Planned`, `Não feito → Missed`. Missed rows are dropped after validation and reconciliation.
- **Public row** of the `Cronograma` = `Curso` equal to the `cronograma_key` of some course with `publicar=sim` whose competency (at least one) also has `publicar=sim`.
- **Course:** `hours_done` = Σ Done; `hours_planned` = Σ Done + Σ Planned. Status: Done if `hours_planned > 0` and there is no Planned; In progress if `hours_done > 0` and there is Planned; Planned otherwise. `status_manual` (Done or In progress) overrides everything (Done: hours_done = hours_planned = `horas_manual` or 0; In progress with `done/total`: hours_done = done, hours_planned = total). `Cronograma` rows of a manual course do not change the course's hours, but they count in the weekly chart and in `study_start`.
- **Competency:** sum of the linked public courses (a course with N competencies counts in full in each one). `pct = round(100 * done / planned, 1)`; if `planned == 0`, `pct = null` (R1). Status: Done if it has courses, all Done, and done = planned; In progress if done > 0, if some linked course has already started (In progress or Done) **or** if the competency has a linked public project (practice counts as progress, even without course hours); Planned if `planned == 0`; Not started otherwise.
- **KPIs:** sums over **distinct** public courses (no double counting). `study_start` = `studying_since` from `config/site.yaml` when set (courses taken before the `Cronograma`); otherwise, the earliest date with a public Done row.
- **Weekly (R4):** ISO weeks starting on Monday; cumulative public Done hours. Generated only if the number of weeks between the first and last week with Done (inclusive) is ≥ `chart_min_weeks` (default 4).
- **Modules:** status comes from the `Spark & Databricks` tab (`Feito → Done`, others → Planned), without hours.

## Flow and orchestration

`publish.yml`:
- Triggers: `schedule: cron "0 9 * * *"` (06:00 BRT) and `workflow_dispatch` (R6).
- `concurrency: { group: publish, cancel-in-progress: false }`.
- Permissions: `contents: write` (snapshot commit), `pages: write`, `id-token: write`.
- Steps: checkout → setup-python 3.12 → `pip install .` → `roadmap build --source sheets --out dist --snapshot data/published.json` → if `data/published.json` changed, commit by `github-actions[bot]` with the message `data: snapshot YYYY-MM-DD` → `actions/upload-pages-artifact` (dist) → `actions/deploy-pages`.
- If the build exits with a code ≠ 0, the commit and deploy steps do not run; Pages keeps the last valid version (R7). When the next run passes, things go back to normal with no intervention.

`ci.yml` (push and PR): `ruff check`, `pytest`, `roadmap build --source fixture --fixture tests/fixtures/valid.json --out dist`. It never uses the secrets.

Reprocessing and backfill: there is no state of its own. Every run recalculates everything from the spreadsheet, and any manual run is equivalent to a full backfill.

## Quality and observability

- **RNF-Q 1–7** in `validate.py`, all collected before failing (the email shows all problems at once). Each `Issue` has `tab`, `row` (spreadsheet row number, starting at 1), `rule` (`Q1`…`Q8`), `message`. The message may only quote values from the columns read (`Data, Curso, Horas, Status`, `Publico` columns, `Módulo, Tema, Horas, Status`) and **never** the forbidden term found (it quotes only the field and the id).
- Year inference (Q2): starts at `start_year`; the year advances when the row's month is lower than the previous row's month. An invalid date (e.g. 31/02) is an `Issue`.
- Reconciliation (Q7): compares with the totals in rows 1–3, before any filter: `Horas concluídas = Σ Feito`, `Horas não feitas = Σ Não feito`, `Horas planejadas = Σ of all rows`. Formula confirmed on 2026-11-27 with the real data: Σ of the 102 rows = 133.5 = "Horas planejadas" (K1 resolved). Tolerance 0.1h.
- Tests: unit tests per module with synthetic fixtures; a "golden" test compares the `published.json` generated from `tests/fixtures/valid.json` with `tests/fixtures/expected_published.json`; a determinism test runs the build twice and compares the bytes.
- Observability: the job summary (`$GITHUB_STEP_SUMMARY`) shows counts (rows read, public rows, issues per rule) and no content from non-public cells. Failure = native GitHub Actions email (A6).
- Site quality (R9): manual Lighthouse mobile check in T15 (target ≥ 90 in Performance and Accessibility). The HTML uses no JS, the font is the system font and the CSS is inline/single.

## Security and governance

- **Credential:** Google Cloud service account with no roles in the project. The spreadsheet is shared with the SA's email as **Viewer**. Since 2026-11-29 there is no key: CI gets a short-lived token via GitHub OIDC (Workload Identity Federation) and impersonates the SA; the Google Cloud side is Terraform in `infra/` (see `specs/infra-terraform`, ADR-13 to ADR-17). *Before:* the key JSON lived in the `GOOGLE_SA_JSON` secret. The spreadsheet ID lives in the `SHEET_ID` secret.
- **Forbidden terms:** `FORBIDDEN_TERMS` secret (one per line). The search is case-insensitive, after normalizing accents, on whole words (space, hyphen and underscore inside the term are equivalent: `acme-corp` = `acme corp` = `acme_corp`; glued variants like `acmecorp` must be added to the list), over all published text (`published.json` + `content/` Markdown + `config/site.yaml`). In tests, the list is passed as a parameter with fictitious terms (`acme-corp`).
- **Public repo:** no raw data, no real fixtures, no versioned `dist/` (`.gitignore`). The only versioned data is `data/published.json`, which has already gone through the allowlist.
- Privacy: only Lucas's professional data, no analytics or cookies.

## Cost estimate

| Item | Cost |
|---|---|
| GitHub Actions (public repo) | R$ 0 (unlimited for public repos) |
| GitHub Pages | R$ 0 |
| Google Sheets API + service account | R$ 0 (well below the quota) |
| Domain | R$ 0 in the MVP (github.io subdomain) |
| **Total** | **R$ 0/month** |

## ADRs

### ADR-01: GitHub Actions + GitHub Pages
- **Context:** R$ 0 target, mandatory public repo (R5), failure notice with no extra setup (A6), daily and manual scheduling (R6).
- **Options:** (a) Actions + Pages; (b) Actions + Cloudflare Pages; (c) build on Vercel/Netlify.
- **Decision:** (a), with a `github.io` subdomain.
- **Consequences:** a single service for cron, secrets, alerts and hosting. There is no per-PR preview (acceptable). A custom domain can come later with just the `CNAME` file. See the risk of the cron being disabled for inactivity.

### ADR-02: Python + Jinja2, static HTML without JS
- **Context:** the pipeline is a Data Engineering portfolio piece; Lighthouse ≥ 90.
- **Options:** Jinja2; Python + Astro; Streamlit/Evidence.
- **Decision:** a single Python project. The weekly chart is an SVG generated in Python (`chart.py`).
- **Consequences:** a single stack and almost zero JS. The look depends on custom, simple, responsive CSS.

### ADR-03: Long-format `Publico` tab as the single allowlist, linked by exact name
- **Context:** R8 (only publish what is marked), Q6, Q7. The `Cronograma`'s `Curso` column has few fixed values.
- **Options:** several tabs (`Publico_Cursos`, ...); one long tab with `tipo`; a synthetic key in the `Cronograma`.
- **Decision:** one `Publico` tab with a `tipo` column. Courses link to the `Cronograma` by the exact `Curso` value (`cronograma_key`).
- **Consequences:** Lucas changes nothing in the `Cronograma`. If a public `cronograma_key` matches no `Cronograma` row, that is only a warning (course with no sessions yet), not a block. Renaming a course in the `Cronograma` requires updating `Publico`. Unmapped `Curso` values are left out by default.

### ADR-04: Minimization at extraction + secrets in GitHub
- **Context:** R8 and A5. The repo and the logs are public.
- **Decision:** read only the allowed ranges (the `Atividade` column, the `Observação` column and the `Entrevistas` tab never leave Google); SA with `spreadsheets.readonly` scope; `GOOGLE_SA_JSON`, `SHEET_ID` and `FORBIDDEN_TERMS` as GitHub Secrets. *Revised by ADR-15 of `specs/infra-terraform` (2026-11-29): the `GOOGLE_SA_JSON` key was replaced by keyless OIDC; the Google Cloud identifiers became secrets and literals blocked by the scanner (ADR-17).*
- **Consequences:** it is impossible to leak what was not read. The logs never quote the forbidden term found. Tests use fictitious terms.

### ADR-05: Case studies and long texts in Markdown in the repo
- **Context:** Q3. The `job-search-agent` case study (private repo) is long, formatted text.
- **Decision:** `content/cases/<project_id>.md`, rendered with markdown-it-py into `cases/<id>.html`. The "How this site works" text lives in `content/about.md`.
- **Consequences:** the text gets diffs and review, but editing requires a commit. The Markdown also goes through the forbidden-term check. A public project with no `url` and no `.md` blocks publication (RNF-Q 5).

### ADR-06: Cards per competency
- **Context:** Q2; reading in 1–2 min, often on a phone.
- **Decision:** single page: hero (profile + KPIs), weekly chart (if any), one card per competency (status, % bar, courses with modules in `<details>`, projects), course/certification list, project cards, "How this site works". One `cases/<id>.html` page per case study.
- **Consequences:** semantic HTML without JS (native `<details>`), easy to keep accessible.

### ADR-07: Snapshot = `data/published.json` committed only when it changes
- **Context:** retention of versioned snapshots, idempotency (R6) and date of the last update (R5).
- **Decision:** the bot commits `data/published.json` only if the content changed. `data_updated_at` = date (UTC, `YYYY-MM-DD`) when the published content last changed: if the freshly generated JSON, without `data_updated_at`, equals the previous snapshot, the previous date is kept; otherwise, today's date is used. The site shows "Data last updated: <date>".
- **Consequences:** with the same spreadsheet, the JSON and the HTML come out byte-for-byte identical. The git history becomes the version history (diff and rollback via `git revert`).

### ADR-08: `Cronograma` as the single source of hours; Missed excluded; modules as a checklist
- **Context:** the "Não feito" status exists in the real spreadsheet. The `Spark & Databricks` tab has hours (14h/module) that diverge from the `Cronograma`.
- **Decision:** hours and % come only from the `Cronograma`; Missed stays out of calculations and the site; modules appear only with Done/Planned; `status_manual` covers courses completed before the plan (e.g. FDE). *Revised by ADR-10.*
- **Consequences:** a single rule for all competencies. Course hours may look lower than the official workload, because only recorded sessions count.

### ADR-10: Courses outside the `Cronograma` and competency status (2026-11-27)
- **Context:** the AI Data Engineering competency showed as Planned (0h), even though there was already one completed course (AIDE, 70h), one in progress (FDE, 105 of 384h) and a hands-on project. Neither course has rows in the `Cronograma`, and ADR-08 only covered `status_manual=Done`.
- **Options:** (a) log these courses' hours in the `Cronograma` (pollutes the weekly plan with past hours); (b) a new column in the `Publico` tab for the total workload (changes the extracted range, ADR-04); (c) extend `status_manual` to `In progress` and accept `done/total` in `horas_manual`.
- **Decision:** (c). `status_manual` ∈ {Done, In progress}. `horas_manual`: Done → number (total workload, optional); In progress → `done/total` (optional; a number alone is invalid; done ≤ total). Competency status: Done only with all courses Done; In progress if there are completed hours, a started course or a linked public project. KPI start date configurable (`studying_since` in `config/site.yaml`).
- **Consequences:** no change to the extracted range or the spreadsheet schema. The manual hours must be updated by hand by Lucas (the course's `horas_manual` cell). The "% of plan" now mixes `Cronograma` hours with declared hours.

### ADR-11: English as a profile line, not as a course (2026-11-27)
- **Context:** English is an entry filter for remote jobs abroad. English study is in the `Cronograma` with short sessions and several absences, and the school's name is in the private vocabulary (`config/guardrails.yaml`) and outside the allowlist (R8).
- **Options:** (a) don't show it; (b) a "Professional English" card/course with `Cronograma` hours; (c) a line at the top, configured in `config/site.yaml`, without hours.
- **Decision:** (c). `languages: list[str]` in `SiteConfig`, rendered in the hero right below the links. Current text: `English: B2 · ongoing coaching (speaking & writing)`. The `Cronograma` rows of the English course stay outside the allowlist and the school's name stays in the private vocabulary.
- **Consequences:** the level is declared by Lucas and updated by hand in `config/site.yaml`. It does not mix language hours with the technical "% of plan" nor expose the regularity of the sessions.

### ADR-12: Architecture diagrams as static SVG generated by Archify (2026-11-27)
- **Context:** technical recruiters want to see the architecture, not just read about it. The site uses no JS (ADR-02), and Archify's interactive HTML brings JS and almost 1 MB. The diagram that already exists in the job agent's private repo is in Portuguese, names the job platform and links private code.
- **Options:** (a) embed Archify's interactive HTML (breaks ADR-02); (b) draw SVG/CSS by hand; (c) keep the diagram source in the repo (`diagrams/*.architecture.json`, Archify input), generate the HTML with `archify finalize` and export a static SVG with `export-svg.mjs`, which goes into `static/diagrams/`.
- **Decision:** (c). Public, English versions written for the site: the job agent's is derived from the private diagram, with only the open sources, no code links (`repository`/`sources` absent) and the company filter described generically. The render copies `static/diagrams/*.svg` to `dist/diagrams/` and the templates show `<figure><img loading="lazy" alt>` when the file exists (`roadmap-site.svg` on the home page, `<project.id>.svg` in the case study). Position: at the end, after the explanatory text (in "How this site works", after the text and before the last-run line; in the case study, after the text), so the diagram works as a summary of what the reader just read *(revised on 2026-11-27, T26)*.
- **Guardrails:** `.svg` joins the allowed file types and is scanned as markup (text, attributes, comments and links), like HTML. An SVG with `<script`, `<foreignObject`, `on*=` attributes or a non-allowed external `href` blocks the deploy.
- **Consequences:** the diagram does not update itself; when the architecture changes, regenerate it with Archify and commit the SVG. The job agent's public version is an abstraction: it is not the full map of the code.

## Risks / Open items

| # | Risk / item | Impact | Mitigation / next step | Owner |
|---|---|---|---|---|
| K1 | The "Horas planejadas" formula (row 1) may not be Σ of all rows | Reconciliation blocks every publication | T6 confirms the formula with a local probe on the real data, without committing data; adjust the rule if needed | Lucas + main session |
| K2 | GitHub disables the cron of public repos after 60 days without repo activity | The 24h SLO breaks silently | The snapshot commits (almost daily) count as activity. If it goes more than 50 days without changes, run the workflow manually. Noted in the README | Lucas |
| K3 | Renaming a course in the `Cronograma` silently disconnects its hours | % drops without an error | Validation: a public course with already-published hours that disappears from the `Cronograma` raises a Q5 `Issue` (compares with the previous snapshot) | T7 |
| K4 | Out-of-order `Cronograma` rows break year inference | Wrong dates | Q2 blocks a future date > 1 day (except "A fazer") and months that "go back" more than once a year | T5 |
| K5 | Hand-written English text with errors | Bad impression on recruiters | Manual review by Lucas in T15 before putting the link on the CV | Lucas |
| K6 | The `Publico` tab does not exist yet | Blocks the first real deploy | T14: Lucas creates the tab following the `docs/publico-template.csv` template | Lucas |
| K7 | GitHub username and final repo name | `base_url` and links | Fill in `config/site.yaml` in T14 | Lucas |

### ADR-09: Defense in depth against leaks (2026-11-27)
- **Context:** Lucas asked for a guarantee that nothing sensitive goes live. The original Q8 check only looked at the data (JSON + Markdown), not at the final HTML, the published site or the repository.
- **Decision:** three layers, all with messages that state only *where* and *what kind*, never the content found:
  1. **Pre-deploy** (`roadmap build`): the rendered HTML/CSS and the snapshot go through `leakscan`: forbidden terms (secret), secret patterns (keys, tokens, service account email, spreadsheet URL), PII (email, CPF, phone), runtime literals (spreadsheet ID, SA identifiers), the spreadsheet's private vocabulary (`config/guardrails.yaml`), link and file-type allowlists. Failed → nothing is written or published.
  2. **Post-deploy** (`roadmap audit-live`, `audit.yml` workflow daily and after each publish): crawler of the live site with the same rules.
  3. **Repository** (`roadmap audit-repo`): versioned files + all patches and messages in the history (`fetch-depth: 0`).
- **Evals:** `evals/leak_cases.yaml` (68 labeled cases: terms, obfuscation via tags/entities/zero-width/fullwidth, secrets, PII, vocabulary, links, active SVG (ADR-12) and false positives; the email regex requires a letters-only TLD, so as not to confuse npm versions like `pkg@0.128.0`), run in CI and in the audit (`roadmap eval-leaks`). Fake secrets are written in pieces so the repo itself passes the audit.
- **Consequences:** more aggressive normalization (removes invisible characters; `_` counts as a separator), so false positives are possible and block the deploy, which is preferable to a leak. Client/employer names never go into `guardrails.yaml` (public), only into the secret.
