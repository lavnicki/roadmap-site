# i18n-pt-en — Spec

> Status: Phase 2, 2026-11-30. Extends `specs/roadmap-site` (R1–R9, ADR-01..12) and `specs/infra-terraform` (ADR-13..17). ADRs for this feature start at ADR-18 (see `design.md`). Fast mode: phases 1–3 merged.

## Problem

The site is English-only. Its main audience is foreign recruiters, but Brazilian recruiters and hiring managers also receive the link from the CV and LinkedIn, and some of them read Portuguese more comfortably. Today there is no way to show them the same page in Portuguese.

## Goal and success metric

Goal: every page of the site can be read in English or Brazilian Portuguese, switched with one control, on the same URL, without breaking the daily pipeline or weakening the leak protection (ADR-09).

Success metric (all of them):

1. On the home page and on every case page, the EN | PT toggle switches every visible text (UI strings, profile, competencies, courses, projects, about text, case text, KPIs, dates and status labels). The only exceptions are the architecture diagrams (ADR-20), proper nouns and course provider names.
2. `?lang=pt` opens the page directly in Portuguese; a page without `?lang` and without a saved choice opens in English.
3. With JavaScript disabled, the page shows English only, exactly as today, and shows no toggle.
4. The pre-deploy leak scan, the live audit and the eval suite cover the Portuguese text with the same rules, and the suite still scores 100% recall and precision.
5. The daily publish never fails because a translation is missing.

## Out of scope

- A separate `/pt/` URL, hreflang tags or language-specific SEO (ADR-18 chose one URL).
- Translating the architecture diagrams (ADR-20).
- Detecting the browser language.
- Machine translation at build time.
- Languages other than EN and PT-BR.

## Personas and stakeholders

- **Foreign recruiter** (primary): must see exactly what they see today, in English, by default.
- **Brazilian recruiter / hiring manager**: switches to PT once; the choice is remembered on later visits.
- **Owner**: writes the PT text (sheet columns and repo files) and reviews the drafts.

## Functional requirements

### R1 — Language toggle on one URL
As a visitor, I want an EN | PT control at the top of every page, so that I can read the page in my language without leaving it.
- **Given** a page loaded with JavaScript, **when** I press PT, **then** every translatable text switches to Portuguese without a reload, the `<html lang>` becomes `pt-BR`, the document title switches, and the control shows PT as pressed (`aria-pressed`).
- **Given** a page in PT, **when** I press EN, **then** it goes back to English.
- **Given** JavaScript disabled, **then** only the English content is visible and the control is not shown.

### R2 — Language selection order and sharing
As a visitor, I want the page to open in the language I chose, and a shared link to keep its language.
- **Given** a URL with `?lang=pt` or `?lang=en`, **then** that language is shown, whatever was saved.
- **Given** no `?lang` but a saved choice in this browser, **then** the saved language is shown.
- **Given** neither, **then** English is shown.
- **Given** I press a language, **then** the choice is saved in this browser and the URL is updated without a reload (`?lang=pt` for PT, no parameter for EN), keeping any `#fragment`.
- **Given** browser storage is blocked, **then** the toggle still works for the current page; only the memory is lost.

### R3 — Portuguese text for sheet data
As the owner, I want to write the Portuguese names and descriptions in the `Publico` tab, next to the English ones, so that both texts are kept in one place and pass the same allowlist.
- **Given** a published row with `nome_pt` / `descricao_pt` filled, **then** the PT version shows them.
- **Given** a published row with one of them empty, **then** the PT version shows the English text for that field, the publish succeeds, and the run logs one warning per missing field and lists them in the job summary.
- **Given** the `Publico` tab still has only the 15 old columns, **then** the parse accepts it and treats every PT field as missing.

### R4 — Portuguese text for repo content and UI strings
As the owner, I want the fixed texts (UI labels, profile headline/summary/languages, the about text and each case) in Portuguese, versioned in the repo.
- **Given** the UI string catalog, **then** EN and PT have exactly the same keys (a test fails otherwise).
- **Given** a case or the about text without a `.pt.md` file, **then** the PT version shows the English text and the run logs a warning.
- **Given** numbers and dates in PT, **then** they use the Brazilian format (`12,0 h`, `38,5%`, `set. 2026`).

### R5 — Leak protection covers both languages
As the owner, I want the Portuguese text held to the same rules as the English text.
- **Given** a forbidden term, secret-like string, personal data or disallowed link only in the PT text, **when** the build scans the page, **then** the deploy is blocked.
- **Given** a PT case file, **then** the content rules in `tests/test_content.py` apply (no job-platform names, no excluded-company list).
- **Given** a rendered page with any script other than the single allowed `lang.js` reference (an inline script, a different `src`, or an `on*=` event handler attribute), **then** the deploy is blocked.

### R6 — The site describes itself honestly
As a visitor, I want "How this site works" to stay accurate.
- **Given** the home page, **then** the about text and the `serve` step no longer claim "no JavaScript"; they state that the only script is a language toggle, with no cookies and no tracking.

## Non-functional requirements

- **Performance:** one extra request (`lang.js`, under 2 KB). The HTML roughly doubles in size (both languages inline, ADR-18), which is acceptable for a page of this size.
- **Accessibility:** the toggle is a group of two `<button>`s with `aria-pressed`, reachable by keyboard; each language block has its own `lang` attribute; element ids stay unique.
- **Security:** a `Content-Security-Policy` meta tag allows scripts only from the site itself (ADR-19). No inline script, no third-party script, no cookies.
- **Compatibility:** existing anchors (`#competencies`, `#how-this-site-works`…) keep working in EN.
- **Maintainability:** fallback to EN everywhere, so a new sheet row never blocks the publish.
- **Language:** artifacts, ADRs and code in English; only the PT content is in Portuguese.

## Assumptions

- The owner adds the `nome_pt` and `descricao_pt` columns as P and Q of the `Publico` tab and fills them in; Claude can draft the text for review.
- Claude drafts `about.pt.md`, the PT case file, the PT block of `site.yaml` and the PT string catalog, and the owner reviews them in the PR.
- Course provider names and project/course proper names may stay identical in both languages.

## Open questions

- Should the CV and LinkedIn link to the PT version (`?lang=pt`) for Brazilian applications? Owner: owner, together with the open CV/LinkedIn placement decision.
- PT translation of the language line (`English: B2 · ongoing coaching (speaking & writing)`): the school name stays out in both languages. Owner: owner, in the PR review.
