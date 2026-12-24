# Personal Finance App

*Public repository. The code and its test data are public; my financial data is not, so there is no demo. The code, specs and docs are in Portuguese.*

## Problem

My accounts, cards and loans live in different banks, and none of them shows the number I need: how much is left after the next card bill. Installments make it harder, because a purchase today takes money from the months ahead. I wanted one read-only view of everything, without copying statements into a spreadsheet.

## Architecture

- **Ingestion:** a scheduled job reads accounts, transactions, card bills and loans through Open Finance, using Pluggy as the provider. The provider sits behind an interface, so tests and local runs use a fake one. The app never moves money.
- **Idempotent sync:** raw payloads are stored first, then normalized. Running the same sync twice changes nothing, and it never undoes a correction I made by hand.
- **Rules:** categories, installments and transfers between my own accounts are pure functions with no I/O and no clock, so every rule is testable with a fixed date.
- **Database:** Postgres with row-level security forced on every user table, even though there is one user today. Isolation is a property of the database, not of each query.
- **Web app:** server-rendered pages (FastAPI, Jinja2, HTMX) for what is left after the next bill, spending by category, installments, connections and categories.

## How it was built

AI agents wrote the code from specs, inside the Agent Software Factory, another project on this site: one model builds, a different one reviews, and automatic gates decide whether a pull request can be merged. The repository has {finance_prs} merged pull requests, and the design records {finance_adrs} ADRs. I approve every production deploy.

## Stack

Python, FastAPI, Jinja2, HTMX, Postgres (Supabase), Pluggy, Google Cloud (Cloud Run, Cloud Scheduler, Secret Manager), Terraform, GitHub Actions, pytest.

## Results

- **In production since December 2026,** for one user: me.
- **{finance_tests} automated tests,** all on fictitious data. A scan on every pull request looks for personal data.
- **Not built:** budgets, budget alerts, recurring payments, balance forecast and access for other people. The first full month of real use has not been reconciled either.
