# job-triage-agent — Spec

> Status: draft, 2026-12-08, awaiting owner approval. ADR-41 (see `design.md`).

## Problem

The agent project is published as "Job Search Agent", at `cases/job-search-agent.html`, with anchors `#project-job-search-agent`. Its card, case page, stack tags and diagram should describe it as a triage agent: it reads postings, filters them with deterministic rules, scores the fit with Claude, and a person reviews every result.

## Goal and success metric

Goal: rename the project to **Job Triage Agent** / **Agente de Triagem de Vagas** and update its copy in EN and PT, without breaking links that are already published.

Success metric (all of them):

1. The rendered pages (EN and PT, visible text, `<title>`, meta description and Open Graph tags) contain none of: "Job Search Agent", "Agente de Busca de Vagas", "Playwright", "company filter", "blocklist", nor text about applications or form submission. The only exception is the old case URL inside the redirect page.
2. `cases/job-search-agent.html` redirects to `cases/job-triage-agent.html`, keeping `?lang=` and the `#anchor`.
3. Every internal link works; `pytest`, `roadmap eval-leaks`, the publish and the audit stay green.
4. A rebuild from the sheet keeps the change (the sheet cells are updated, not only the repository).

## Requirements

- **R1 Name and id**: The project id is `job-triage-agent`. Its titles are "Job Triage Agent" (EN) and "Agente de Triagem de Vagas" (PT). The case page is `cases/job-triage-agent.html` and the home anchor is `#project-job-triage-agent`. The id, titles, description, stack and the intro text come from the `Publico` tab; the case text, diagram and metrics mapping come from the repository.
- **R2 Description**: The card and the case meta/Open Graph description, set in the sheet (`descricao_en`, `descricao_pt`), are:
  - EN: "Personal AI agent, built spec-first, that reads job postings, filters them with deterministic rules and scores how well they fit a profile using Claude. A human reviews every result. Includes prompt-injection detection and an eval suite."
  - PT: "Agente pessoal de IA, construído a partir de specs, que lê vagas, filtra com regras determinísticas e pontua a aderência a um perfil usando o Claude. Uma pessoa revisa cada resultado. Inclui detecção de prompt injection e uma suíte de evals."
- **R3 Stack**: The stack tags and the case Stack section have no Playwright.
- **R4 Case copy**: Problem, Triage pipeline, Human in the loop and Evals as tests describe a rule filter and human review, with no applications, form submission, dry-run or company blocklist. Collection keeps open APIs and public career pages. Test and eval counts stay as project totals.
- **R5 Diagram**: The case diagram has no apply step, application form or company filter; the filter is a rule filter. Its alt text follows the new title.
- **R6 Old URL**: Given a `redirects` entry in `config/site.yaml`, the build writes a page at the old path that sends the visitor to the new path with the same query and hash (through `lang.js`), with a `<noscript>` meta refresh and a plain link as fallback. The page is `noindex`, has a canonical link to the new page, loads no counter and passes the leak scan. A redirect never overwrites a generated page.

## Out of scope

- Changing the agent's code (the demo is changed in the agent's own repository).
- Rewriting older specs that mention the old id; they record what was true then.
