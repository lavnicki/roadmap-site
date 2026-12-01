# Evidence layers — Design

## Overview

```mermaid
flowchart LR
  S[Publico tab<br/>A..U] --> P[parse<br/>PublicoRow + evidencia/aspecto/demo_url]
  P --> V[validate Q5<br/>kinds, layers, infra rules]
  P --> E[evidence check<br/>public: file exists<br/>private: hash in data/evidence.json]
  V --> T[transform<br/>PublishedData v3]
  E --> T
  M[metrics<br/>pytest count, leak evals,<br/>agent snapshot] --> T
  T --> R[render<br/>hero, cards, How it runs]
  R --> G[leak scan, unchanged] --> D[deploy]
  L[owner PC:<br/>roadmap verify-evidence] -. commits .-> J[data/evidence.json<br/>row id → sha256]
  J --> E
```

## Sheet (`Publico` tab)

New columns after R (`tipo_competencia`):

| Col | Name | Used by | Content |
|---|---|---|---|
| S | `evidencia` | `infra` | Path relative to the project repository root, e.g. `.github/workflows/publish.yml` |
| T | `aspecto` | `infra` | `where` · `provisioning` · `deploy` · `permissions` · `failure` |
| U | `demo_url` | `projeto` | `https://` URL of a public demo (optional) |

New `tipo` values (existing: `competencia`, `curso`, `projeto`, `modulo`):

| tipo | id | Text columns | Other columns |
|---|---|---|---|
| `perfil` | `intro-work`, `intro-direction`, `meta` (exactly these) | `descricao_en` / `descricao_pt` | `nome_en` = short label (not shown) |
| `evidencia` | any slug | `nome_en` / `nome_pt` = one bullet | `pai` = an `experience` competency |
| `skill` | any slug | `nome_en` = skill as shown (PT optional) | `ordem` = display order |
| `infra` | any slug | `nome_en` / `nome_pt` = one claim | `pai` = project, `aspecto`, `evidencia` |

`tipo_competencia` accepts `experience`, `practice`, `learning`.

## Components

| File | Change |
|---|---|
| `src/roadmap/extract.py` | Range `Publico!A1:U`. |
| `src/roadmap/parse.py` | 21-column header; 18-column header stays accepted (legacy); new tipos and `practice`; fields `evidencia`, `aspecto`, `demo_url`. |
| `src/roadmap/models.py` | `PublicoRow` new fields; `Competency.kind` adds `practice`, new `evidence: list[Bullet]`, `practice_links: list[str]`; `Project` adds `demo_url`, `infra: list[InfraClaim]`, `tests: int \| None`, `eval_cases: int \| None`; `Profile` drops `summary`/`subtitle`, adds `intro_work`, `intro_direction`, `meta`, `skills` (+ PT fields); `Delivery` keeps only per-source counts; `Operations` removed; `schema_version` 3. |
| `src/roadmap/validate.py` | Rules of ADR-28..30 (Q5). |
| `src/roadmap/evidence.py` (new) | Public path check, private hash check, `verify_private` for the CLI. |
| `src/roadmap/metrics.py` | Remove Actions API, `tasks_since_launch` and the aggregate keys. |
| `src/roadmap/placeholders.py` | `KEYS` = `site_tests`, `agent_tests`, `leak_cases`, `agent_eval_cases`, `leak_precision`, `leak_recall`, `agent_specs`, `agent_adrs`. |
| `src/roadmap/config.py` | `SiteConfig` drops `summary`, `subtitle`, `platform` (and in `pt:`); adds `project_metrics`. |
| `src/roadmap/cli.py` | New `verify-evidence` command; build calls the evidence check; no operations fetch. |
| `templates/partials/*` | Hero, competency card, project card, case page, how-it-works (ADR-28, 31, 32). |
| `content/about*.md`, `content/cases/*.md` | CR-7 text; the case loses its hand-written "How it runs" (now from the sheet). |
| `config/strings.yaml` | New labels EN/PT; KPI labels removed. |
| `.github/workflows/publish.yml` | Build job drops `actions: read`. |
| `diagrams/roadmap-site.architecture.json` + SVG | Node `metrics` sublabel `tests, evals` (no deploys). |

## Data model (published snapshot v3)

```python
class Bullet(_Model):
    text: str
    text_pt: str | None = None


class InfraClaim(_Model):
    id: str
    aspect: Literal["where", "provisioning", "deploy", "permissions", "failure"]
    text: str
    text_pt: str | None = None
    evidence_url: str | None  # GitHub blob URL for this repository; None for a private repository
```

`Profile`: `name`, `headline`, `links`, `intro_work`, `intro_work_pt`, `intro_direction`, `intro_direction_pt`,
`meta`, `meta_pt`, `skills: list[str]`. Before the 21-column header exists, the three texts fall back to empty
strings and the hero hides them (safe order).

Loading a v2 snapshot as `previous` must work: a `model_validator(mode="before")` on `PublishedData` drops
`operations`, the removed `Delivery` keys and the removed `Profile` keys, and sets `schema_version` to 3.

## Flow

1. extract → parse → validate (as today, plus the new Q5 rules).
2. Evidence check (ADR-29) on public `infra` rows → issues (Q5) block like any other.
3. transform builds v3; per-project counts from `config.project_metrics` (project id → placeholder keys).
4. Render, leak scan, deploy: unchanged.

## Quality and tests

- Unit: parse (both headers), validation rules, evidence checks (temp dirs, fictitious paths), transform, config.
- Render tests on the fixture: R1 forbidden words, R4 no aggregates and no KPI block, R7 limits, R3 labels and no
  meter on `experience`/`practice`, R6 links.
- Fixtures (`tests/fixtures/`) use fictitious text only ("Example work sentence.", "acme-style" slugs).

## Security and governance

- Private evidence paths exist only in the sheet. `data/evidence.json` stores `sha256(row_id + "\n" + path)` per
  row; messages name the row id only; the snapshot holds no path.
- No new credential; `actions: read` is removed.

## ADRs

### ADR-28: Competencies show their evidence layer; only `learning` shows progress

- **Context:** one competency kind described professional experience and another study; project practice had no
  kind. A percentage next to professional experience measures a course, not the competency.
- **Options:** (a) keep two kinds; (b) three kinds with per-kind rendering; (c) free-text label per competency.
- **Decision:** (b). `experience` (no progress; evidence bullets from `evidencia` rows; linked courses as
  "deepening" with their own progress), `practice` (no progress; links to the projects' `How it runs`),
  `learning` (progress allowed). The kind is sheet data validated by pydantic and Q5. Supersedes ADR-22.
- **Consequences:** a new kind needs code and strings; labels are fixed and bilingual.

### ADR-29: Infrastructure claims require verifiable evidence

- **Context:** infrastructure claims about the projects were free text. A claim must point to the file that
  proves it, and claims about undeployed infrastructure must not be published.
- **Options:** (a) free text with manual review; (b) one sheet row per claim with an evidence path checked at
  build time; for the private repository, (b1) a read-only credential for it in CI, or (b2) a hash written by a
  local command.
- **Decision:** (b) + (b2). Public repository (this one): the path must be a tracked file in the checkout; the
  claim links to `repo_url/blob/main/<path>`. Private repository: `roadmap verify-evidence --project <id>
  --repo <path>` (owner's machine) checks each path exists and writes `data/evidence.json` with
  `{"projects": {<project>: {"rows": {<row_id>: sha256(row_id + "\n" + path)}, "generated_at",
  "source_commit"}}}`; the build recomputes the hash
  from the sheet and requires a match. Missing evidence, unknown aspect, a path with `..` or a leading `/`, or
  future-work wording block the deploy.
- **Consequences:** no new credential in the public pipeline. The owner re-runs `verify-evidence` after changing
  an agent `infra` row. A hash of a guessable path can be brute-forced; acceptable because paths are not secret,
  only kept out of the public repository.

### ADR-30: Work-layer text lives only in the sheet

- **Context:** the hero summary and skill chips were in `config/site.yaml`, in the public repository.
- **Decision:** `perfil`, `evidencia` and `skill` rows in `Publico`, behind the same allowlist, leak scan and PT
  fallback as other rows. `SiteConfig` drops `summary`, `subtitle` and `platform`. Work-layer texts must not
  contain "streaming" (Q5). Headline, `meta` and title must not contain "platform" or "infrastructure" (Q5 for
  the sheet text, config validator for the headline).
- **Consequences:** hero text changes need no commit. Templates hold no career text; fixtures are fictitious.

### ADR-31: Numbers only per project, never aggregated

- **Context:** the top block summed tests and evals across projects and showed deploy and uptime counters.
- **Decision:** remove the top block, the Actions API read (ADR-26), `tasks_since_launch` and the aggregate
  placeholders. Each project card shows its own `tests` and `eval_cases`, mapped in `config/site.yaml`:
  `project_metrics: {roadmap-site: {tests: site_tests, evals: leak_cases}, job-search-agent: {tests: agent_tests,
  evals: agent_eval_cases}}`. The footer keeps the build date and the data date. Supersedes ADR-26 and the
  aggregate part of ADR-23.
- **Consequences:** fewer numbers on the page; the build no longer needs `actions: read`.

### ADR-32: "How this site works" proportional to the project

- **Context:** the section had seven subsections, some about process.
- **Decision:** one paragraph, at most four bullets (allowlist, tested leak scanner, fail-closed deploy, the
  infrastructure in one line), one sentence on AI coding agents with the owner's specification, design and
  review, then the site's `How it runs` claims in a `<details>` block, then the diagram. A test limits the bullets
  to four and rejects "Change management" and "Observability" headings. Supersedes R7 of `specs/derived-numbers`.
- **Consequences:** the detail moves to the evidence links and the repository.

### ADR-33: Reserved example domains are not personal data in repository content

- **Context:** tests that create temporary git repositories set a fictitious author address on an RFC 2606
  domain. The repository audit reported it as an email address, and the address is already in the history,
  so the daily audit failed on a false positive.
- **Options:** (a) rewrite the public history; (b) accept addresses on reserved domains (`example.com`,
  `example.org`, `example.net`, and the `.example`, `.test`, `.invalid` TLDs) in repository content only.
- **Decision:** (b). `REPO_CONTENT_ALLOWED_EMAILS` = the existing allowlist plus reserved domains, used only by
  `audit-repo` for tracked files, patches and commit messages. The published-site scan and the commit-author
  check (`--strict-authors`) keep the previous allowlist unchanged.
- **Consequences:** no history rewrite. Reserved domains cannot belong to a person, so no real address is
  accepted; the leak eval suite is unchanged and stays at 100% recall and precision.

### ADR-37: Practice links as blocks; competency cards sized to content

- **Context:** the `practice` card had two bare underlined links and, stretched by the grid to the height of
  its neighbour, a large empty area below them (owner review, 2026-12-01).
- **Options:** (a) keep equal heights and only style the links; (b) style the links and let competency cards
  size to their content; (c) add project stacks to fill the card.
- **Decision:** (b). Each practice link is a block (`.link-block`: title, mono `How it runs →` hint);
  `.card.layer` uses `align-self: start`; `.card-head` wraps, so the long `practice` pill stays inside a narrow card. Project cards keep equal heights; their `How it runs` link is a `.button` like the other card actions (↓ in-page, → to the case page). (c) repeats the project cards.
- **Consequences:** competency cards in one row can end at different heights; no new script or string beyond
  reusing `project.how_it_runs`.

## Risks

| Risk | Mitigation | Owner |
|---|---|---|
| Sheet change and code merge out of order | New rules only with the 21-column header | main session |
| Agent evidence hashes go stale | Build fails with the row id; owner re-runs `verify-evidence` | owner |
| Removing `actions: read` breaks a step | Publish run after merge, before the sheet change | main session |
| PT text missing for new rows | Existing EN fallback + warning | owner |
