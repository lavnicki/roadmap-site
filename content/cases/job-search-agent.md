# Job Search Agent

*Private repository: this page summarizes the project.*

## Problem

Searching for jobs across several boards is repetitive, and most postings are not a fit. Some postings should never get an application at all, so the search needs hard rules, not just preferences. An LLM can help rank postings, but it cannot be trusted to make the final decision or to enforce those rules.

## Architecture

- **Collection:** open job APIs and the public career pages of companies I approve. New sources plug in behind the same interface. Postings are deduplicated across sources and stored in SQLite with a full status history.
- **Triage pipeline:** every posting goes through the same steps: a deterministic, **fail-closed company filter** (any company can be added to a blocklist in configuration), language and remote filters, a **prompt-injection detector**, and an LLM score. Triage can only block or rank. It never approves.
- **LLM layer:** pluggable provider, either local (Ollama, nothing leaves the machine) or the Claude API. The model may only *add* restrictions. If it fails, the posting waits for review instead of passing.
- **Human in the loop:** only I approve a posting. Before any submission the company filter runs again on the live page, and the form is submitted only after my explicit confirmation. Dry-run is the default.
- **Interfaces:** one private web app (FastAPI on Cloud Run) for phone and desktop, behind a Google sign-in gate that only lets me and my own PC worker in. A CLI and a local-only mode remain.

## How it was built

The project follows **spec-driven development (SDD)**: every feature starts as a spec (problem, requirements with acceptance criteria), then a design with ADRs, then a task list, and only then code. The project has {agent_specs} specs and {agent_adrs} ADRs.

## How it runs

- **Where:** collection from the open sources runs as a scheduled cloud job (Cloud Run, triggered by Cloud Scheduler), keyless through workload identity, with its state in a private bucket. It only collects, deduplicates and applies the deterministic filters; it never scores and never acts. The web app and its single SQLite database (in a private bucket, saved before every reply) also run in the cloud, and the app imports the collector's output through the company filter again. A worker on my computer polls the app and runs what needs the machine: the browser for applications and the LLM scoring, so the resume never leaves it. Every score the worker sends is checked by the company filter again.
- **Gates before any external action:** the fail-closed company filter at collection, the same filter again on the live page right before submitting, a prompt-injection check, and my explicit confirmation. Dry-run is the default, so nothing is sent unless I turn it off for that run.
- **On failure:** a posting whose filter or score fails waits for review instead of passing; a failed cloud run sends only a short failure notice with the step that failed, never posting content, and the next scheduled run starts clean. Nothing is ever submitted on an error path.

## Stack

Python, Pydantic, Playwright, FastAPI, SQLite, Claude API, Ollama, pytest, Google Cloud (Cloud Run, Cloud Scheduler), Terraform.

## Results

- **Evals as tests:** {agent_eval_cases} labelled cases for scoring, eligibility, prompt injection, the company filter and generated answers. They make it possible to compare models and providers before switching.
- **{agent_tests} automated tests.**
- **Cost control:** a per-search cap on how many postings go to the paid model, and usage reports by source.
