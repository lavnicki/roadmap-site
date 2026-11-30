# roadmap-site — Spec

> Status: approved (Phase 2), revised on 2026-11-27 after reading the real spreadsheet. Technology-agnostic document: the "how" lives in `design.md`.
> Language: **all site content is in English**. Sheet, tab, column and status names (`Publico`, `Cronograma`, `Feito`, …) stay in Portuguese because they are the literal values the pipeline reads.

## Problem

Lucas's path from Senior Data Engineer to AI Data Engineer is tracked in a private Google Sheets spreadsheet ("Plano de Estudos"). The spreadsheet mixes the study plan with personal notes (about the job search, courses dropped from the plan, interview preparation) and is in Portuguese, with pt-BR formats. That is why it cannot be shown to recruiters and hiring managers outside Brazil, and today there is no public, trustworthy way to prove this path.

## Goal and success metric

**Goal:** a public website, in English, that shows in 1–2 minutes of reading:
1. the study path organized by competency;
2. the hands-on projects linked to each competency;
3. the courses and certifications (completed and in progress);
4. progress in hours over time.

The content comes from the spreadsheet, which is the **single source of truth**. The spreadsheet → site pipeline itself works as a data engineering portfolio piece.

**Success metric:** by ~2027-01-26 (2 months), the site link is on the CV and LinkedIn and has been used in applications and conversations with recruiters.

**Supporting metrics (verifiable):**
- The site is at most 24h behind the spreadsheet on ≥ 95% of days.
- Zero occurrences of confidential content published (see R8).

## Out of scope

- The `Observação` column and any personal or job-search note.
- The `Entrevistas` tab.
- Courses dropped from the plan (the HermesAgent and Engenharia Agêntica bootcamps).
- Login, multi-user, content editing through the site.
- DevSpeak and English study.
- Any information about the current client (the project Lucas is allocated to today).
- Use of the site as a product by other people (template, SaaS).
- A Portuguese version of the site.

## Personas and stakeholders

| Persona | Role | What they need |
|---|---|---|
| **Foreign recruiter** (primary) | Reads the site from the CV/LinkedIn, in 1–2 min, often on a phone | Quickly understand the focus (AI Data Engineering), what is already done and whether there is hands-on proof |
| **Technical manager / hiring manager** | Assesses technical depth | See projects, architecture, stack and the site's own pipeline |
| **Lucas** (owner/maintainer) | Updates only the spreadsheet | Never edit the site by hand; be sure nothing private leaks; know when an update fails |

## Functional requirements

### R1 — Path by competency
As a **recruiter**, I want to see the competencies of the path (e.g. "LLM Engineering", "Spark & Databricks") with each one's status and % progress, to understand focus and maturity in a few seconds.
- **Given** the `Publico` tab has competencies marked as public
  **When** the site is generated
  **Then** each competency appears with its name and description in English, status (Not started / In progress / Done) and % progress.
- **Given** a competency with courses linked in the `Cronograma`
  **When** the % is calculated
  **Then** % = "Feito" hours ÷ ("Feito" hours + "A fazer" hours) of the linked courses. "Não feito" rows (missed sessions) count on neither side and never appear on the site.
- **Given** a competency with no planned hours
  **When** the site is generated
  **Then** it appears with no % bar and no division by zero: "In progress" if it has at least one linked public project (hands-on work in progress), otherwise "Planned".
- **Given** a competency with some linked course already started (In progress or Done) but not all completed
  **When** the site is generated
  **Then** it appears as "In progress", and only becomes "Done" when all linked courses are Done. *(revision 2026-11-27, ADR-10)*
- **Given** the `Spark & Databricks` track is public and modules are mapped **and marked as public** in the `Publico` tab (optional: since 2026-11-27 the modules have `publicar=não`, so the site does not get too granular)
  **When** the site is generated
  **Then** the card shows the list of modules (English name + Done/Planned) as a checklist, **without hours**. Track hours and % come only from the `Cronograma`.

### R2 — Linked hands-on projects
As a **technical manager**, I want to see each competency's hands-on projects, with description, stack and link, to assess whether the study turned into practice.
- **Given** a public project with a public repository
  **When** the site is generated
  **Then** the card shows title, short English description, stack, linked competency(ies) and a link to the repository.
- **Given** a project with a private repository (e.g. `job-search-agent`)
  **When** the site is generated
  **Then** the card leads to a **written case study** on the site (problem, architecture, stack, results) and shows no repository link.
- **Given** a project linked to a non-public competency
  **When** the site is generated
  **Then** the project does not appear (or appears only under the public competencies, if it has more than one).

### R3 — Courses and certifications
As a **recruiter**, I want to see the list of courses and certifications with status and, when available, a credential link, to validate the training.
- **Given** a course mapped in the `Publico` tab and marked as public
  **When** the site is generated
  **Then** it appears with English name, provider, competency, status and hours (completed/planned).
- **Given** a completed course with a certificate URL
  **When** the site is generated
  **Then** the "View credential" link appears.
- **Given** a course that exists in the `Cronograma` but is not mapped in the `Publico` tab
  **When** the site is generated
  **Then** it does **not** appear on the site (see R8).
- **Given** a course taken outside the `Cronograma` (e.g. completed before the plan, or in progress at a different pace), with a manual status in the `Publico` tab *(revision 2026-11-27, ADR-10)*
  **When** the site is generated
  **Then** it appears with the manual status. If Done, it shows the stated total workload (e.g. 70h). If In progress, it shows the stated done/total (e.g. 105/384h). Without stated hours, it appears without hours. These hours count toward the KPIs and the competency %.

### R4 — Progress in hours
As a **recruiter**, I want to see trustworthy progress numbers, to perceive consistency and study volume.
- **Given** any amount of history
  **When** the site is generated
  **Then** the block shows KPIs: hours completed, % of the total plan, courses completed / total and study start date.
- **Given** that studying started before the `Cronograma` existed *(revision 2026-11-27)*
  **When** the site is generated
  **Then** the start date comes from a configured value (`studying_since`), not from the first row of the `Cronograma`.
- **Given** fewer than 4 weeks of history with completed hours
  **When** the site is generated
  **Then** the time chart does **not** appear; only the KPIs and the per-competency bars.
- **Given** 4 or more weeks of history
  **When** the site is generated
  **Then** a chart of cumulative completed hours per week also appears.
- Only `Cronograma` rows whose course is public count in the calculations (R8). Hours of out-of-scope courses count in neither the numerator nor the denominator.

### R5 — "How this site works"
As a **technical manager**, I want to see how the site is fed, to assess the data engineering skill behind it.
- **Given** the published site
  **When** the reader opens the "How this site works" section
  **Then** they see a short diagram of the flow (spreadsheet → validation → data → site), the stack used, the link to the project's public repository and the date/time of the last successful update.
- **Given** the published site *(revision 2026-11-27, ADR-12)*
  **When** the reader opens "How this site works" or the case study of a project that has a diagram
  **Then** they see an architecture diagram in English (static image, readable on phone and desktop, with alt text), with no links to private code. The case study diagram follows the same content rules as the case study text (R8).

### R6 — Update from the spreadsheet
As **Lucas**, I want the site to update itself from the spreadsheet, so I never need to edit it by hand.
- **Given** the spreadsheet changed
  **When** the scheduled daily update runs
  **Then** the site reflects the change within 24h at most.
- **Given** Lucas wants to publish right away
  **When** he triggers a manual update
  **Then** the site is regenerated with the spreadsheet's current data.
- **Given** the spreadsheet did not change
  **When** the update runs
  **Then** the published site stays the same (generation is idempotent and deterministic).

### R7 — Validation and safe failure
As **Lucas**, I want invalid data to block publication, so a recruiter never sees a broken or wrong site.
- **Given** invalid data (see the quality rules in RNF-Q)
  **When** the update runs
  **Then** publication is **blocked**, the site keeps the last valid version and Lucas gets a notice saying which tab, which row and which rule failed.
- **Given** an update that failed
  **When** the next update with valid data runs
  **Then** the site goes back to updating normally.

### R8 — Allowlist publication and confidentiality
As **Lucas**, I want only content explicitly marked as public to go to the site, to guarantee that no personal note and nothing about the current client leaks.
- **Given** a row of the `Publico` tab with a publish flag ≠ "sim"
  **When** the site is generated
  **Then** that row and everything that depends only on it do not appear.
- **Given** any site content
  **When** the site is generated
  **Then** no text comes from the `Observação` column, the `Entrevistas` tab or free-text columns of the `Cronograma` (`Atividade`). From the `Cronograma`, the site uses only date, course, hours and status.
- **Given** a list of forbidden terms kept outside the public repository (e.g. the current client's name)
  **When** the update runs
  **Then** if any forbidden term appears in the content to publish, publication is blocked (R7).
- **Given** a written project case study *(revision 2026-11-27)*
  **When** it is published
  **Then** it does not name job platforms (neither in the text nor in the page address) and does not say which companies the project excludes; exclusion rules appear only generically ("configurable company filter").
- **Given** the intermediate data and the update logs
  **When** they are publicly available (repository, artifacts)
  **Then** they contain only data already filtered by the allowlist.

### R9 — Quick, accessible reading
As a **recruiter**, I want to read the site in 1–2 min, including on a phone, to decide quickly whether a conversation is worth it.
- **Given** the home page
  **When** it is opened
  **Then** the top shows name, target title ("Senior Data Engineer → AI Data Engineer"), a 1–2 sentence summary, links (LinkedIn, GitHub; CV out of the MVP) and the main KPIs, without scrolling on desktop.
- **Given** the primary audience is foreign recruiters *(revision 2026-11-27, ADR-11)*
  **When** the home page is opened
  **Then** the top shows a language line ("English: B2 · ongoing coaching (speaking & writing)"), from configuration, without hours, without % and without the language school's name, which stays blocked (R8). English study is not part of competencies, courses or KPIs.
- **Given** a phone (width ≥ 360px)
  **When** the site is opened
  **Then** all content is readable, with no horizontal scrolling.
- **Given** the published site
  **When** it is assessed with a standard audit tool (e.g. Lighthouse)
  **Then** it scores ≥ 90 in Performance and Accessibility.

## Non-functional requirements

### Sources and owners
| Source | Owner | Use on the site |
|---|---|---|
| Google Sheets "Plano de Estudos", `Publico` tab (new, to be created) | Lucas | Curated mapping: competency → course → project, English texts, links, publish flag |
| Same spreadsheet, `Cronograma` tab | Lucas | Only date, course, hours and status |
| Same spreadsheet, `Spark & Databricks` tab | Lucas | Only module, hours and status, and only if the track is mapped in the `Publico` tab. **Never** the `Observação` column |
| Written case studies of private projects | Lucas | English Markdown in the site repository (ADR-05) |

### Volume and growth
Trivial volume: hundreds of rows/year (~1 row per study day, dozens of courses/projects). There is no scale requirement.

### Frequency and latency
- Scheduled daily batch + on-demand manual trigger (R6).
- SLO: site at most 24h behind the spreadsheet on ≥ 95% of days. A failure is not an urgent incident: the site stays up with the previous version.

### RNF-Q — Data quality rules (they block publication, R7)
1. **Schema:** the expected tabs and headers exist (`Cronograma` with its header on row 4; total rows 1–3 are ignored).
2. **Dates:** `Data` in dd/mm format is a valid calendar date. The year is inferred from the chronological order of the rows: the plan starts in the configured start year and, when the month "goes back" (e.g. 12 → 01), the year advances. The inferred date cannot be more than 1 day in the future, except for "A fazer" rows.
3. **Hours:** `Horas` is a valid pt-BR number (decimal comma, e.g. "2,0"), with 0 ≤ hours ≤ 12 per row.
4. **Status:** only "Feito", "A fazer" or "Não feito" (normalized to Done / Planned / Missed). Missed does not count in calculations or on the site.
5. **Referential integrity:** every public course in the `Publico` tab has an English name and a valid competency; every public project has an English description and (a public link **or** a written case study).
6. **Uniqueness:** competency, course and project IDs/names are unique in the `Publico` tab.
7. **Reconciliation:** the calculated sums match the three totals in rows 1–3 of the `Cronograma` ("Horas planejadas", "Horas concluídas", "Horas não feitas"; tolerance 0.1h), considering all rows before the publish filter. If they do not match, publication is blocked, because it means the parsing is wrong.
8. **Confidentiality:** no forbidden term appears in the content to publish (R8).

### History and retention
- The spreadsheet is the source of truth; the site keeps no state of its own.
- Each successful publication keeps a versioned snapshot of the published data (allows comparing versions and rolling back).
- The hours history comes from the `Cronograma` itself (it does not depend on snapshots).

### Privacy, LGPD/GDPR and access
- The only personal data published is Lucas's own, with his consent (name, professional links). No third-party data.
- The spreadsheet stays private. The update's read access uses a **read-only** credential, which is never in the repository or in the logs.
- No tracking cookies or analytics requiring a consent banner in the MVP.

### Consumers
Only the public static site (browser). There is no API, BI or ML/LLM consuming the data.

### Cost
Target of **R$ 0/month** in infrastructure (free tiers). A custom domain, if used, is the only accepted cost (~US$ 10–15/year), to be decided in the design.

### Maintenance
- Lucas's flow: edit the spreadsheet and that's it. No mandatory manual step to publish.
- Adding a new competency, course or project = adding a row to the `Publico` tab, with no code change.

## Assumptions

- A1: Lucas will create and maintain the `Publico` tab, with all public texts written in English by him. The site does not translate automatically.
- A2: The 4-week threshold to show the time chart (R4) is configurable. 4 weeks is the initial value.
- A3: The plan's start year is 2026 (configurable). Year inference assumes rows in chronological order in the `Cronograma`.
- A4: The `Spark & Databricks` tab is the breakdown of a track that also appears in the `Cronograma`. Its modules appear on the site only as sub-items of that track, if it is public.
- A5: The site's code repository will be public (required for R5). Therefore no credential, forbidden-term list or unfiltered raw data can go into it.
- A6: Failure "notice" (R7) = a notification Lucas already gets with no extra setup (e.g. email from the execution platform itself). The channel is decided in the design.

## Open questions

All Phase 2 questions were resolved in the design (2026-11-27):

| # | Question | Resolution |
|---|---|---|
| Q1 | Hosting and domain | GitHub Actions + GitHub Pages, github.io subdomain (ADR-01) |
| Q2 | Visual format of the path | Cards per competency (ADR-06) |
| Q3 | Where the written case studies live | Markdown in the repo, `content/cases/<project_id>.md` (ADR-05) |
| Q4 | Google Sheets credential | Service account with read-only scope, JSON in a GitHub Secret (ADR-04) |
| Q5 | Forbidden-term list | GitHub Secret, tested with fictitious terms (ADR-04) |
| Q6 | `Publico` tab schema | See `design.md`, "Data model" |
| Q7 | `Cronograma` ↔ courses link | Exact name from the `Curso` column (`cronograma_key`), validated (ADR-03) |
| Q8 | CV link | Out of the MVP |

New open items are in `design.md`, section "Risks / Open items".

> **Revision 2026-11-30:** the site is bilingual (EN default, PT-BR via a toggle on the same URL) and ships one script, the language toggle. See `specs/i18n-pt-en` (R1–R6, ADR-18..21).

> **Revision 2026-11-30 (repository audit):** `audit-repo --strict-authors` accepts personal GitHub noreply addresses (`<id>+<user>@users.noreply.github.com`) and, as committer, exactly GitHub's own web-flow address (`noreply` at `github.com`), the identity GitHub uses when a pull request is merged on github.com or through `gh pr merge`. Any other author or committer email still fails the audit. The content and history scans are unchanged.
