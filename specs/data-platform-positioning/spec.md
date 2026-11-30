# Data Platform positioning — Spec

> Status: Phase 2, 2026-11-30, awaiting owner approval. Change request CR-1..CR-8.
> Design: `design.md` (ADR-22..ADR-27). Tasks: `tasks.md`.

## Problem

The site presents the owner as "Senior Data Engineer → AI Data Engineer". The career direction changed to
data engineering with an infrastructure focus (Data Engineer → Data Platform Engineer → platform Tech Lead).
Today the site works against that:

- The headline, title and metas name a target role the owner no longer pursues.
- The owner's main area, Data Platform Engineering, shows "In progress · 15.4%", which reads as "masters 15% of
  his own field". The percentage is the progress of one course, not of the competency.
- The top block shows study numbers (35.2% of plan, 187 h, 1 of 3 courses), not delivery evidence.
- Several numbers on the site are hand-written and already stale (`more than 200 tests` while 246 are
  collected; `Around 490 automated tests`, `70+ labelled cases`, `9 specs and 11 ADRs` in the agent case).
- "How this site works" is a narrative of pipeline steps, not the operational guarantees a platform team
  evaluates.

## Goal and success metric

Present the owner as **Senior Data Engineer, data platforms & infrastructure**, with the site and the agent as
evidence of platform engineering, and the study path as context.

Success metric (checked on the live site after deploy, both languages):

1. No "AI Data Engineer" as a target role and no "→" in the header, `<title>`, meta description or Open Graph.
2. No percentage or progress bar next to any `experience` competency.
3. Every number shown on the site comes from a derived source; a test fails if a content file, string or
   config contains a hand-written count (ADR-25).
4. All existing gates pass unchanged: validation, allowlist, leak scan, leak evals, daily audit.

## Out of scope

- Any change to the data pipeline, the gates or the scanner beyond what the new fields need.
- Changing the job agent's code. Only a read-only counting command runs against its checkout.
- Removing any course. Forward Deployed Engineer stays as a record.

## Personas and stakeholders

- **Hiring manager / platform tech lead** (primary reader): wants evidence of reliable pipelines, gated
  releases, least privilege and operational discipline.
- **Technical recruiter**: reads the headline, chips and the top numbers in under a minute.
- **Owner (Lucas)**: maintains the sheet; approves specs, ADRs and sheet changes.

## Functional requirements

- **R1 Headline and metas (CR-1)**: As a reader, I want the header to say who the owner is today.
  - Given the built site, when I read the header, then the title is `Senior Data Engineer`, the subtitle is
    `Data platforms & infrastructure` (PT: `Plataformas de dados e infraestrutura`), and the introduction is
    about reliable pipelines, gated automated deploys, cloud infrastructure and the data and AI workloads the
    platform serves.
  - Given the built `index.html`, then `<title>`, `meta description`, `og:title`, `og:description`, `og:type`
    and `og:url` reflect that positioning, and none of them, nor the headline, contains `AI Data Engineer` or
    `→`.
- **R2 Skill chips (CR-2)**: Given `config/site.yaml`, when the hero renders, then the chips appear in the
  config order: `AWS · Databricks · Spark · Terraform · CI/CD (GitHub Actions) · Data quality gates ·
  Spec-driven development · LLMs · Evals & guardrails`. The order lives only in config.
- **R3 Competency kinds (CR-3)**: As a reader, I want experience and study shown differently.
  - Given a published competency of kind `experience`, then its card shows `Production experience ·
    deepening` (PT: `Experiência em produção · aprofundando`), no percentage, no hours meter and no
    progress bar at competency level; its linked courses show their own hours and status as deepening.
  - Given a competency of kind `learning`, then its card shows `Ongoing study` (PT: `Estudo contínuo`) and
    may keep its percentage.
  - Given a published competency with an empty or invalid kind, when the pipeline runs, then validation
    fails (rule Q5), the deploy is blocked and the previous version stays live.
  - Data Platform Engineering is `experience`, order 1; AI Data Engineering is `learning`, order 2 (sheet data).
- **R4 Delivery numbers on top (CR-4)**: Given a build, then the top block shows, all derived (ADR-23):
  published projects; automated tests (this repo + agent); eval cases (leak scanner + agent); successful
  deploys; days in operation. Hours studied and "Studying since" move to the courses section with less
  emphasis; the plan percentage leaves the top.
- **R5 Courses (CR-5)**: Given the courses section, then every published course is listed (including Forward
  Deployed Engineer) with its own hours and status, and no course title appears in the headline or metas.
- **R6 Projects (CR-6)**: Given the projects section, then the site comes first and the agent second (sheet
  `ordem`). The site's title is `Portfolio Site — gated, fail-closed data pipeline`, and its description ends
  with `{N} tests · {M}-case labeled eval suite for the leak scanner`, where N and M are filled at build time.
  The agent keeps its description plus one sentence on how it is operated (runs locally, mandatory human
  approval, fail-closed filter).
- **R7 Operational guarantees (CR-7)**: Given "How this site works", then it is organized as: Least
  privilege; Gates before release; Fail-closed deploy & rollback; Post-deploy audit; Testing the guardrail
  (measured precision and recall); Change management (`{K}` tasks delivered since launch); Observability (last
  successful deploy and data update date in the footer). The pipeline steps remain as one short line; the
  architecture diagram stays last.
- **R8 Agent case "How it runs" (CR-8)**: Given the agent case page, then a short `How it runs` section says
  where it runs, which gates exist before any external action and what happens on failure. The page names no
  job platform and no excluded company; its numbers are derived (ADR-24). The diagram stays last.
- **R9 No hand-written numbers**: Given any text shown on the site (content files, strings, site config,
  sheet text), when it contains a count of tests, eval cases, tasks, specs or ADRs, then it comes from a
  placeholder filled at build time; a hand-written count fails CI (ADR-25).

## Non-functional requirements

- **Confidentiality**: unchanged rules: no employers or clients on any page; no job platforms or excluded
  companies on the case page; every new text passes allowlist, leak scan and audit. The agent snapshot holds
  counts only, never names (ADR-24).
- **Least privilege**: no new credential. The deploy stats use the workflow's `GITHUB_TOKEN` with
  `actions: read`.
- **Fail-closed**: an unknown placeholder, an invalid competency kind or a failed test collection blocks the
  deploy. Only the Actions API stats degrade softly (previous value + warning), because they are display
  data, not a guardrail.
- **Bilingual**: every new string and content section exists in EN and PT (ADR-18..21 still apply).
- **Cost**: publish run time grows by about 30 s (dev deps + collection). No paid service.

## Assumptions

- The owner adds column R (`tipo_competencia`) to the `Publico` tab **before** the code is merged. Current
  code reads `A1:Q`, so the extra column is ignored until then (safe order).
- The owner runs `roadmap agent-metrics` locally after relevant changes in the agent repo and commits the
  snapshot. A snapshot older than 30 days shows a warning in the job summary but does not block.
- Launch = task T17 of `specs/roadmap-site`. "Tasks delivered since launch" counts checked tasks after it.

## Open questions

- The current agent case names job APIs and ATS vendors in "Architecture". That breaks the "no job platforms
  on the case page" rule (today's test only checks one name). T10 makes it generic and widens the test; owner
  to confirm the wording in the diff review.
- The weekly progress chart is study data. T8 moves it into the courses section with the hours. Owner to
  confirm in the diff review.
- Diagram emphasis on gates and rollback (CR-7, optional) needs an Archify re-export on the owner's machine
  (T13, manual).
