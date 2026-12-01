# Job Search Agent

*Private repository: this page summarizes the project.*

## Problem

Searching for jobs across several boards is repetitive, and most postings are not a fit. Some postings should never get an application at all, so the search needs hard rules, not just preferences. An LLM can help rank postings, but it cannot be trusted to make the final decision or to enforce those rules.

## Architecture

- **Collection:** open job APIs and the public career pages of companies I approve. New sources plug in behind the same interface. Postings are deduplicated across sources and stored in SQLite with a full status history.
- **Triage pipeline:** every posting goes through the same steps: a deterministic, **fail-closed company filter** (any company can be added to a blocklist in configuration), language and remote filters, a **prompt-injection detector**, and an LLM score. Triage can only block or rank. It never approves.
- **LLM layer:** Claude scores postings, through Claude Code on my subscription or through the Claude API, behind one pluggable provider interface. The model may only *add* restrictions. If it fails, the posting waits for review instead of passing.
- **Human in the loop:** only I approve a posting. Before any submission the company filter runs again on the live page, and the form is submitted only after my explicit confirmation. Dry-run is the default.
- **Interfaces:** one private web app (FastAPI) for phone and desktop, and a worker on my computer for the steps that need it. A CLI and a local-only mode remain. Where each part runs is listed under How it runs.

## How it was built

The project follows **spec-driven development (SDD)**: every feature starts as a spec (problem, requirements with acceptance criteria), then a design with ADRs, then a task list, and only then code. The project has {agent_specs} specs and {agent_adrs} ADRs.

## Stack

Python, Pydantic, Playwright, FastAPI, SQLite, Claude API, Claude Code, pytest, Google Cloud (Cloud Run, Cloud Scheduler), Terraform.

## Results

- **Evals as tests:** {agent_eval_cases} labelled cases for scoring, eligibility, prompt injection, the company filter and generated answers. They make it possible to compare models and providers before switching.
- **{agent_tests} automated tests.**
- **Cost control:** a per-search cap on how many postings go to the paid model, and usage reports by source.
