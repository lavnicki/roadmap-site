# Evidence and derived numbers —Design

> Superseded in part by `specs/evidence-layers` (2026-12-01): R1 headline, R3 competency kinds, R4 numbers on top and R7 "How this site works"; ADR-22 (by ADR-28), ADR-26 and the aggregate part of ADR-23 (by ADR-31).

> Status: Phase 3, 2026-11-30, awaiting owner approval. Implements `spec.md` (R1–R9).
> ADR numbering continues from `specs/i18n-pt-en/design.md` (ADR-18..21).

## Overview

```mermaid
flowchart LR
    subgraph Sheet["Google Sheet (private)"]
        P[Publico A1:R<br/>+ tipo_competencia]
    end
    subgraph Repo["this repo"]
        CFG[config/site.yaml<br/>headline, subtitle, chips]
        CT[content/*.md<br/>with {placeholders}]
        EV[evals/leak_cases.yaml]
        AM[data/agent_metrics.json<br/>counts only, committed]
        SP[specs/*/tasks.md]
    end
    subgraph Publish["publish.yml (daily)"]
        COL[pytest --collect-only] --> M
        API[Actions API<br/>GITHUB_TOKEN actions:read] -. soft .-> M
        M[metrics.build_delivery] --> B[build_published<br/>schema v2]
        B --> F[fill placeholders<br/>unknown key = fail]
        F --> R[render] --> LS{leak scan} --> D[deploy]
    end
    P --> B
    CFG & CT --> F
    EV & AM & SP --> M
    AGENT[(agent repo, local checkout)] -- "roadmap agent-metrics<br/>(owner, local)" --> AM
```

## Components

| File | Change |
|---|---|
| `src/roadmap/extract.py` | `Publico!A1:Q` → `Publico!A1:R` (one more column, ADR-22). |
| `src/roadmap/parse.py` | `PUBLICO_HEADER` gains `tipo_competencia` (18 cols); the 17- and 15-col headers stay accepted as legacy. |
| `src/roadmap/models.py` | `PublicoRow.tipo_competencia`; `Competency.kind`; `Delivery`, `Operations`; `PublishedData.schema_version = 2`. |
| `src/roadmap/validate.py` | Q5: published `competencia` needs a valid kind; non-`competencia` rows must leave it empty. Q5: sheet texts with hand-written counts (ADR-25). |
| `src/roadmap/transform.py` | `kind` on `Competency`; `pct=None` for `experience` (ADR-22). |
| `src/roadmap/metrics.py` (new) | Derived numbers: test collection, leak cases and measured precision/recall, tasks since launch, agent snapshot, Actions stats (ADR-23, 24, 26). |
| `src/roadmap/placeholders.py` (new) | Fill `{key}` in sheet and content text from an allowlist of metric keys; unknown key → error; hand-written-count lint (ADR-25). |
| `src/roadmap/cli.py` | `build` computes delivery/operations; new `agent-metrics` subcommand. |
| `src/roadmap/config.py` + `config/site.yaml` | `subtitle` (EN/PT); new headline/summary; chip order (R1, R2). |
| `config/strings.yaml` | New keys for kinds, delivery KPIs, guarantees, footer (EN/PT). |
| `templates/base.html` | `<title>`, meta description, Open Graph tags; footer with deploy and data dates (ADR-27). |
| `templates/partials/hero.html` | Title + subtitle; delivery KPIs replace study KPIs. |
| `templates/partials/competency_card.html` | Kind label; no competency meter for `experience`; course progress inside the card. |
| `templates/partials/page_index.html`, `course_list.html` | Courses section gets hours studied, "Studying since" and the weekly chart. |
| `templates/partials/how_it_works.html` + `content/about*.md` | Seven guarantees; steps as one short line; diagram last. |
| `content/cases/job-search-agent*.md` | `How it runs`; numbers as placeholders; generic sources. |
| `.github/workflows/publish.yml` | `pip install -e ".[dev]"`; `actions: read`; `GITHUB_TOKEN` env for the build step. |

## Data model

### `Publico` tab: new column R

| Col | Name | Type | Applies to | Rule |
|---|---|---|---|---|
| R | `tipo_competencia` | `experience` \| `learning` | `competencia` | Required when `publicar=sim`; must be empty for other `tipo`s. Anything else → Q5, blocks the deploy. |

Values are literal English tokens (like `status_manual`), not translated.

### Published snapshot (`schema_version: 2`)

```jsonc
{
  "schema_version": 2,
  "competencies": [{ "...": "...", "kind": "experience", "pct": null }],
  "kpis": { "hours_done": 187.0, "courses_done": 1, "courses_total": 3, "study_start": "2026-09-01",
            "hours_planned_total": 532.0, "pct_plan": 35.2 },        // kept in data, not shown on top
  "delivery": {                                                       // ADR-23, changes only on merges
    "projects_published": 2,
    "site_tests": 246, "agent_tests": 815,
    "leak_cases": 81, "leak_precision": 1.0, "leak_recall": 1.0,
    "agent_eval_cases": 120,                                          // illustrative; from the snapshot
    "agent_specs": 11, "agent_adrs": 21,
    "agent_snapshot_date": "2026-11-30",
    "tasks_since_launch": 29
  },
  "operations": {                                                     // ADR-26, null when never fetched
    "deploys_succeeded": 12, "first_deploy": "2026-11-27", "fetched_at": "2026-11-30"   // illustrative
  }
}
```

`days_in_operation` is computed at render time from `first_deploy` and the build date. It is not stored.

### Placeholder keys (ADR-25)

`projects_published`, `site_tests`, `agent_tests`, `tests_total`, `leak_cases`, `agent_eval_cases`,
`eval_cases_total`, `leak_precision`, `leak_recall`, `tasks_since_launch`, `agent_specs`, `agent_adrs`,
`deploys_succeeded`, `days_in_operation`. Integers use the language's number format; precision and recall
render as percentages (`100%` / `100 %` per `fmt_pct`).

### `data/agent_metrics.json` (ADR-24)

```json
{"source_commit": "9888bf3", "generated_at": "2026-11-30", "tests": 815, "eval_cases": 120, "specs": 11, "adrs": 21}
```

Strict pydantic model (`extra="forbid"`): only these six fields, all counts except the commit and date.

## Flow and orchestration

1. `publish.yml` installs `.[dev]` and runs `roadmap build` with `GITHUB_TOKEN` and `actions: read`.
2. `build` parses and validates as today, plus the new Q5 rules.
3. `metrics.build_delivery()` runs `python -m pytest --collect-only -q` from the repo root (fails the build if
   the count cannot be read), loads the leak cases and runs the eval to get precision and recall, counts the
   checked tasks after launch, and loads `data/agent_metrics.json`.
4. `metrics.fetch_operations()` calls the Actions API. On any error it keeps the previous snapshot's
   `operations` and adds a warning to the job summary (ADR-26).
5. `build_published` builds schema v2. A v1 previous snapshot fails to parse and is ignored once (existing
   `_load_previous` behavior): the date moves once and K3 (vanished courses) is skipped for that one run.
6. Placeholders are filled in sheet text, `about*.md` and case files before rendering. An unknown key fails
   the build. The leak scan runs on the rendered output, numbers included, unchanged.

Rollout order (safe with fail-closed):

1. The owner adds column R to the sheet and fills it. Current code reads `A1:Q`, so nothing changes yet.
2. Merge the code. The first run reads `A1:R` with values already in place.
3. The owner updates the sheet texts (titles, descriptions, `ordem`) with placeholders. Until then, the
   hand-written-count rule blocks the deploy if an old description still has a count, so step 3 goes before
   or together with step 2 (see tasks T14).

## Quality and observability

- New tests: both kinds, invalid and missing kind, `experience` has `pct=None` and no `<progress>` in the
  card; placeholders (known, unknown, both languages); hand-written-count lint over `content/`,
  `config/strings.yaml`, `config/site.yaml`; metrics functions with fakes (subprocess, HTTP); header/meta
  acceptance (no `AI Data Engineer`, no `→`, no course title).
- `test_about_texts_quote_the_suite_size` is replaced by the placeholder test: the about texts must use
  `{leak_cases}`, not a number. `test_published_case_counts_match_the_suite` stays for the diagram (the
  diagram is an exported image, so the coherence test remains the derivation, as accepted).
- Job summary warnings: stale agent snapshot (> 30 days), Actions API fallback.
- Footer (ADR-27): last successful deploy date + data update date.

## Security and governance

- No new secret. `GITHUB_TOKEN` gets `actions: read` only in the build job, which already has
  `contents: write` and `id-token: write`. The token is not printed; API responses are reduced to two
  numbers and a date before anything else touches them.
- The agent snapshot is counts only. The counting command never reads company names into the output; a
  test asserts the model rejects extra fields.
- Dev dependencies in publish: pinned by the same `pyproject.toml` that CI uses. They are not part of the
  deployed artifact.
- Confidentiality checks (Q8) and the leak scan run on the filled text, so a placeholder cannot smuggle
  anything the scanner would block.

## Cost estimate

About 30 s more per publish run (dev install + collection + one extra eval run). Within the free tier.
About 2 days of work in total.

## ADRs

### ADR-22: Experience competencies do not show calculated progress

- **Context:** a competency's percentage is the sum of its courses' hours. For the owner's main area this
  shows 15.4%, which reads as mastery of the field, not as the progress of one course.
- **Options:** (a) keep the percentage and add a caption; (b) hide it in the template only, keep `pct` in
  the data; (c) a competency kind in the sheet (`experience` | `learning`), validated by pydantic and Q5;
  `experience` gets `pct=None` in the transform and no meter in the template; courses keep their own hours.
- **Decision:** (c). The kind is data owned by the sheet, like every other published fact. The transform,
  not the template, drops the number, so it never reaches `published.json` or any page.
- **Consequences:** one more extracted column (`A1:R`), a deliberate widening of ADR-04's range, limited to
  a public, allowlisted tab. A missing or invalid kind blocks the deploy. The displayed status comes from
  the kind, not from the hours rule of ADR-10, which still runs for `learning`.

### ADR-23: Delivery numbers are derived at build time; tests counted by collection in publish

- **Context:** the top block should show delivery evidence, and no number may be hand-written. Sources
  differ: this repo (public, available in CI), the agent (private), GitHub Actions history.
- **Options for this repo's test count:** (a) `pytest --collect-only` in publish; (b) run the whole suite in
  publish and count passes (new gate, out of scope); (c) CI writes the count to a committed file (more bot
  commits, more moving parts).
- **Decision:** (a), chosen by the owner. Leak cases and measured precision/recall come from the eval file
  and an eval run in the build. Projects come from the published snapshot. Tasks since launch are counted
  from `specs/*/tasks.md` (checked tasks; for `specs/roadmap-site` only those under `## Post-launch
  changes`). Tests total = this repo + agent snapshot.
- **Consequences:** publish installs dev dependencies. Collection counts collected tests, not passed ones;
  `main` only receives merges with green CI, so they match in practice. A failed collection fails the build.

### ADR-24: Agent metrics as a committed, counts-only snapshot

- **Context:** the agent repo is private. Reading it from CI would need a new credential with access to
  private code, against the least privilege the site shows.
- **Options:** (a) read-only PAT in CI; (b) a local command writes counts to `data/agent_metrics.json`,
  committed, with source commit and date; (c) no agent numbers.
- **Decision:** (b), chosen by the owner. `roadmap agent-metrics --repo <path>` counts collected tests
  (sum of `file.py: N` lines or `N tests collected`), eval cases (`len(cases)` in each `evals/*_cases.yaml`),
  spec folders in `docs/specs/` and ADR files in `docs/adr/`. Only those numbers are written.
- **Consequences:** the numbers lag the agent repo until the owner reruns the command. The build warns when
  the snapshot is older than 30 days. The snapshot passes the repo audit like every committed file.

### ADR-25: Numbers in text are placeholders; hand-written counts fail CI

- **Context:** `about.md`, the agent case and the sheet descriptions quote counts that drift (`more than
  200`, `Around 490`, `9 specs and 11 ADRs`). Today one test pins the leak-case count by regex, case by case.
- **Options:** (a) more pin tests per number; (b) Jinja in content (content becomes code, larger attack
  surface); (c) `{key}` placeholders from a fixed allowlist of metric keys, filled before rendering, plus a
  lint that rejects a digit followed by a counted noun.
- **Decision:** (c). Unknown key → build error. Lint pattern (case-insensitive, EN and PT):
  `\b\d[\d.,]*\+?\s+(?:\w+\s+){0,2}(?:tests|testes|cases|casos|tasks|tarefas|specs|ADRs)\b`, applied to
  `content/**/*.md`, `config/strings.yaml`, `config/site.yaml` (test) and to published sheet texts (Q5).
- **Consequences:** writers type `{site_tests} tests`. A legitimate literal like "2 cases" is rejected; it
  must be rephrased. The diagram keeps its coherence test (ADR-12 image, not text).

### ADR-26: Operational metrics from the Actions API, soft-fail, outside the content date

- **Context:** the owner wants successful deploys and days in operation. Both come from the publish
  workflow's run history via `GITHUB_TOKEN` (`actions: read`). They change every day.
- **Options:** (a) fail the build when the API fails; (b) keep the previous snapshot's values with a
  warning; (c) omit them on failure.
- **Decision:** (b). They are display data, not a guardrail, so an API outage must not stop a valid
  content release. `operations` is excluded from the ADR-07 comparison, so "Data last updated" still means
  the content changed. With no previous value, the KPIs are omitted.
- **Consequences:** `published.json` changes every day, so the bot commits a snapshot daily. Side effect:
  the K2 "60 days without activity" risk goes away. The count is "successful runs before this one".

### ADR-27: Footer shows the last successful deploy date

- **Context:** "last run: succeeded" is static text. When a run fails closed, the old page keeps saying it.
- **Decision:** the footer shows `deployed <build date> · data updated <data_updated_at>` in both languages.
  Because a failed run never deploys, a stale deploy date is the visible signal that runs are blocked.
- **Consequences:** the static "succeeded" label is removed. No runtime script is needed.

## Risks

| Risk | Mitigation | Owner |
|---|---|---|
| Code merged before the sheet has column R | Rollout order; legacy header still parses, the Q5 kind rule names the missing value | owner, T14 |
| Hand-written counts left in sheet texts block the deploy | T14 lists every cell to update; the Q5 message names the tab, row and text | owner |
| Agent snapshot goes stale | 30-day warning in the job summary | owner |
| Lint false positive on harmless text | Rephrase; the pattern is narrow (digit + counted noun) | main session |
| Case page names job sources | T10 makes the sources generic and widens the test to a list of platform names | main session |
