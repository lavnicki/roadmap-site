# Evidence layers — Spec

> Status: approved by the owner on 2026-12-01 (CR-1..CR-7). Design: `design.md` (ADR-28..ADR-32). Tasks: `tasks.md`.
> Supersedes parts of `specs/derived-numbers`: R1 (headline), R3 (competency kinds), R4 (numbers on top) and
> R7 ("How this site works").

## Problem

Every sentence on the site belongs to one of three evidence layers, but the page does not say which:

| Layer | What it is | Source |
|---|---|---|
| **Work** | Professional experience | Rows of the private sheet, released by the allowlist |
| **Built here** | What is built and running in the owner's personal projects (this site and the job agent) | The repositories: every infrastructure claim points to a file |
| **Learning** | Ongoing study | Sheet (courses, hours, status) |

Today:

- The hero text and skill chips live in `config/site.yaml` (public repository), not in the allowlisted sheet.
- Competencies show one kind of card for professional experience and none for project practice.
- The top block aggregates numbers across projects (tests, evals) and shows operational counters (deploys, days
  in operation) that do not belong to any layer.
- "How this site works" is long and partly describes process rather than the site.
- Infrastructure claims about the projects are free text with no link to the file that proves them.

## Goal and success metric

Each claim on the site states its layer, and each infrastructure claim is backed by a file.

Success metric (checked on the built site, both languages, and on the live site after deploy):

1. The headline, `<title>`, meta description and Open Graph tags contain neither "platform" nor "infrastructure".
2. No number aggregated across projects; "days in operation" and a deploy count appear nowhere.
3. A published infrastructure claim without valid evidence blocks the deploy (tested).
4. All existing gates pass unchanged: validation, allowlist, leak scan, leak evals, daily audit.

## Out of scope

- Changing the gates, the leak scanner, the audit or the fail-closed behaviour.
- Claims about infrastructure that is not deployed. Such rows are not published (no "planned", no "coming soon").
- Removing any course. Forward Deployed Engineer stays as a record.
- JavaScript beyond the existing language toggle.

## Personas

- **Visitor** (primary): reads the hero and the cards in 1–2 minutes and must tell professional experience from
  project practice and from study.
- **Technical reader**: follows the evidence links to workflows, IaC modules and policies in the repository.
- **Owner (Lucas)**: maintains the sheet; approves specs, ADRs, sheet changes and the public text diff.

## Functional requirements

- **R1 Headline (CR-1)**: Given the built site, then the headline is `Senior Data Engineer` with no subtitle, and
  `<title>`, `meta description`, `og:title` and `og:description` follow it. None of them contains "platform" or
  "infrastructure" (case-insensitive); a violation fails the build. The meta description comes from the sheet
  (`perfil` row `meta`).
- **R2 Two-part introduction (CR-2)**: Given the hero, then it shows two paragraphs from the sheet: `perfil`
  row `intro-work` (Work layer) and `perfil` row `intro-direction` (direction and Built here). No hero prose lives
  in the repository. Given any Work-layer text (`perfil`, `evidencia`, `skill` rows, the description of an
  `experience` competency), when it contains "streaming", then validation fails.
- **R3 Competencies by evidence layer (CR-3)**: `tipo_competencia` is `experience`, `practice` or `learning`;
  anything else on a public competency blocks the deploy.
  - `experience`: label `Production experience`; no percentage, hours meter or progress bar; 3–4 evidence
    bullets (`evidencia` rows); linked courses listed as "deepening" with the course's own progress.
  - `practice`: label `Practicing in personal projects`; no percentage; links to the `How it runs` section of
    each linked project. *Revision 2026-12-01:* each link is a button-style block (project title plus a mono
    `How it runs →` hint), not bare underlined text, and a competency card is as tall as its own content
    (it does not stretch to the height of the tallest card in its row). A project card's `How it runs` link is a
    button like its other actions.
  - `learning`: label `Ongoing study`; percentage allowed; courses and projects as today.
- **R4 No aggregated numbers (CR-4)**: Given the built site, then there is no top numbers block. Hours studied
  and "Studying since" appear only in the courses section. Test and eval counts appear only inside the card of
  the project they belong to, derived at build time. No deploy count, first-deploy date or "days in operation"
  anywhere.
- **R5 Skills in two groups (CR-5)**: Given the hero, then an `At work` list shows the `skill` rows in sheet
  order. Given a project card, then its stack tags are shown as `Built with` for that project.
- **R6 How it runs, with evidence (CR-6)**: Given a public project with `infra` rows, then its `How it runs`
  section lists them grouped by aspect (where, provisioning, deploy, permissions, failure).
  - Given an `infra` row of a project hosted in this repository, when its `evidencia` path does not exist in the
    checkout, then the build fails; when it exists, the claim links to the file on GitHub.
  - Given an `infra` row of a project with a private repository, when its id has no matching hash in
    `data/evidence.json` (written by `roadmap verify-evidence` on the owner's machine), then the build fails. The
    private path never appears in the repository, the snapshot, the site or the logs.
  - Given an `infra` row without `evidencia` or `aspecto`, or with wording about future work ("planned",
    "coming soon", "will", PT equivalents), then validation fails.
  - The job agent's section names no job platform and no excluded company (same rule as the case text).
- **R7 Proportional "How this site works" (CR-7)**: Given the home page, then the section has one short
  paragraph, at most four bullets, one sentence saying the code was written with AI coding agents under the
  owner's specification, design and review, the site's `How it runs` claims (R6) and the diagram last. The words
  "Change management" and "Observability" do not appear as headings.
- **R8 Agent demo link**: Given a project with `demo_url`, then its card and case page show a `Try the demo`
  link (PT `Testar a demo`). *Revision 2026-12-01:* was `Live demo`, which read as a video or a live session.

## Non-functional requirements

- **Confidentiality**: unchanged rules: no employers, clients or client details on any page; Work text only in
  allowlisted sheet rows; test fixtures use fictitious text; private evidence paths only in the sheet.
- **Fail-closed**: invalid kind, missing evidence, unknown aspect, future-work wording, forbidden words in the
  headline or metas, and Work text with "streaming" all block the deploy; the previous version stays live.
- **Derived numbers**: per-project counts come from the existing sources (pytest collection, leak eval suite,
  agent snapshot). Work-layer facts are owner-declared sheet text, not counts, and are not placeholders.
- **Least privilege**: the Actions API read (`actions: read`) is no longer needed and is removed.
- **Bilingual**: every new text has EN and PT (sheet columns P/Q; empty PT falls back to EN with a warning).
- **Static HTML**: no new script; `<details>` is used for collapsible content.

## Assumptions

- The owner adds columns S–U and the new rows to the `Publico` tab (T13). The parser keeps accepting the
  18-column header; the rules that require the new rows (R2 intro rows, R3 evidence bullets) apply only when the
  21-column header is present, so the deploy keeps working between the code merge and the sheet change.
- The owner runs `roadmap verify-evidence` after changing an `infra` row of the agent and commits
  `data/evidence.json`.

## Open questions

- None at approval time.
