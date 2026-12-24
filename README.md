# roadmap-site

roadmap-site is a public portfolio site: competencies by evidence layer (production experience, practice in personal projects, ongoing study), courses, projects and the cases behind them. The site itself is a small gated, fail-closed data pipeline with a daily audit and a labeled eval suite for its own guardrail.

**Live site:** https://lavnicki.github.io/roadmap-site/ (English, with a Portuguese toggle).

The content is generated once a day from a private Google Sheet by a Python pipeline. The pipeline reads only the ranges it is allowed to read, validates them, keeps only the rows explicitly marked for publication, writes a JSON snapshot and renders a static HTML site with Jinja2, in English and Brazilian Portuguese on the same page. The only script is a small toggle for language and theme (`static/lang.js`), which also sends one cookieless page-view count to GoatCounter (spec `visit-counter`). The site is published with GitHub Pages.

If any validation or confidentiality check fails, nothing is published: the last valid version stays online and GitHub sends a failure notification.

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="static/diagrams/roadmap-site.svg">
  <img src="docs/assets/roadmap-site-light.svg" width="620" alt="Architecture: Terraform provisions Workload Identity and its own versioned state in Google Cloud; a GitHub OIDC token becomes a short-lived credential for the daily GitHub Actions run, which extracts, validates, transforms, renders and leak-scans the site before deploying it to GitHub Pages.">
</picture>

The Google Cloud side is Terraform (`infra/`): GitHub OIDC tokens are exchanged through Workload Identity for a short-lived credential that works only on `main`, so no service-account key exists. Drawn with [Archify](https://github.com/tt-a1i/archify) from [`diagrams/roadmap-site.architecture.json`](diagrams/roadmap-site.architecture.json).

### Pipeline detail

```mermaid
flowchart LR
    subgraph Google["Google Sheets (private)"]
        P[Publico tab<br/>allowlist + EN/PT texts]
        C[Cronograma<br/>A1:B3, A4:C, E4:F]
        S[Spark & Databricks<br/>A:D]
    end
    subgraph GHA["GitHub Actions (daily cron + manual)"]
        X[extract<br/>read-only SA, keyless OIDC] --> PA[parse<br/>pt-BR, dates, status]
        PA --> V{validate<br/>RNF-Q 1-7}
        V -- failed --> F[job fails<br/>GitHub email<br/>tab/row/rule]
        V -- ok --> T[transform<br/>allowlist + derived numbers]
        T --> K{confidentiality<br/>RNF-Q 8}
        K -- failed --> F
        K -- ok --> J[data/published.json]
        J --> R[render<br/>Jinja2 + SVG]
    end
    P & C & S --> X
    TF[infra/ Terraform<br/>plan on PR, apply on approval] -. provisions .-> X
    MD[content/*.md<br/>cases, about] --> K
    J -- commit if changed --> REPO[(public repo<br/>versioned snapshot)]
    R --> PAGES[GitHub Pages<br/>user.github.io/roadmap-site]
```

## Run locally with the synthetic fixture

The repository ships only synthetic data. You can build the whole site locally without any Google credentials:

```bash
pip install -e ".[dev]"
pytest -q
roadmap build --source fixture --fixture tests/fixtures/valid.json --config tests/fixtures/site.yaml --guardrails tests/fixtures/guardrails.yaml --content tests/fixtures/content --evidence tests/fixtures/evidence.json --out dist --today 2027-02-01
```

The generated site is written to `dist/`. Open `dist/index.html` in a browser. The fixture has no Portuguese text for some rows, so the build prints `missing PT translation` warnings; they are expected. `tests/test_readme.py` runs this exact command, so it stays in sync with the CLI.

## Publishing setup

The Google Cloud side (APIs, service accounts, Workload Identity Federation and the Terraform state bucket) is code in [`infra/`](infra/), applied by [`.github/workflows/infra.yml`](.github/workflows/infra.yml): `terraform plan` on every pull request (only a summary of addresses and actions is posted, never values) and `apply` on `main` after the owner approves the `infra` environment. The design and decisions are in [`specs/infra-terraform/`](specs/infra-terraform/); the one-time bootstrap, cutover and rollback are in [`docs/infra-bootstrap.md`](docs/infra-bootstrap.md).

There is no service-account key. `publish` and `audit` get a short-lived token from GitHub OIDC with `google-github-actions/auth` and impersonate a read-only service account that has no project roles; Google accepts the token only from this repository's `main` branch.

GitHub Actions secrets (**Settings → Secrets and variables → Actions**). Cloud identifiers are secrets, not variables, so that they are masked in the public logs:

| Secret | Used by | What it holds |
|---|---|---|
| `SHEET_ID` | publish, audit | The ID of the private Google Sheet (the part of the URL between `/d/` and `/edit`). |
| `FORBIDDEN_TERMS` | publish, audit | One term per line. The build fails if any published text contains one of them (case-insensitive, accents ignored, whole words only). |
| `GCP_WIF_PROVIDER` | all | Full resource name of the Workload Identity provider (`terraform output -raw wif_provider`). |
| `READER_SA_EMAIL` | publish, audit | Email of the read-only service account. |
| `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER` | all | Project identifiers; the leak scanner blocks any page that contains them. |
| `TF_PLAN_SA_EMAIL`, `TF_APPLY_SA_EMAIL`, `TF_STATE_BUCKET` | infra | CI identities and the state bucket. |
| `READER_SA_ACCOUNT_ID`, `READER_SA_DISPLAY_NAME`, `GH_REPOSITORY_ID`, `GH_OWNER_ID`, `OWNER_MEMBER` | infra | Terraform variables (`TF_VAR_*`). |

Other setup steps (outside Terraform):

- Share the Google Sheet with the read-only service account's email address as **Viewer**. Do not grant more.
- In the repository, go to **Settings → Pages** and set **Source** to **GitHub Actions**.
- Create the `infra` environment with the owner as required reviewer, limited to `main`.

Secret values never belong in the repository, in logs or in this README.

Build against the real sheet locally, without a key file:

```bash
gcloud auth application-default login --impersonate-service-account=<reader email>
SHEET_ID=<id> FORBIDDEN_TERMS="$(cat terms.txt)" roadmap build --source sheets --out dist
```

## Derived numbers

No number on the site is typed by hand (specs `specs/derived-numbers` and `specs/evidence-layers`).

- Text (sheet cells, `content/*.md`) writes counts as placeholders, such as `{site_tests} tests`. The keys are listed in `src/roadmap/placeholders.py`. An unknown key fails the build, and a typed count (a number followed by tests, cases, tasks, specs or ADRs) fails CI for repository text and validation (Q5) for sheet text.
- This repository's test count comes from `pytest --collect-only` during the publish run, which installs the dev dependencies.
- The finance app and the agent factory live in other public repositories (spec `specs/public-projects`). Their counts come from `data/repo_metrics.json`, written by `roadmap repo-metrics --project <id> --repo <path to a local checkout>`; the same 30-day warning applies.
- The job agent lives in a private repository. Its counts come from `data/agent_metrics.json`, a counts-only snapshot written by `roadmap agent-metrics --repo <path to a local checkout>`. Rerun it after changes there and commit the file; the publish job warns when it is older than 30 days.
- Counts are shown only inside the card of the project they belong to (`project_metrics` in `config/site.yaml`); nothing is summed across projects (ADR-31).

## Evidence layers

Every claim belongs to one layer (spec `specs/evidence-layers`, ADR-28..32):

- **Competency kind** (column R, `tipo_competencia`): `experience` (evidence bullets, no percentage), `practice` (links to the projects' `How it runs`, no percentage) or `learning` (percentage allowed). A public competency without a valid kind blocks the deploy.
- **Profile and skills** come from `perfil` rows (`intro-work`, `intro-direction`, `meta`), `evidencia` rows (bullets of an `experience` competency) and `skill` rows. No profile text lives in the repository.
- **Infrastructure claims** are `infra` rows with `aspecto` (column T: where, provisioning, deploy, permissions, failure) and `evidencia` (column S, a path in the project's repository). For this repository the file must be tracked and the claim links to it. For any other repository, private or public, run `roadmap verify-evidence --project <id> --repo <local checkout>` after changing its rows and commit `data/evidence.json`, which holds only hashes; the build fails on a missing or stale hash. When that repository is public, the claim links to the file on its `main`, so the file must be tracked there. A claim without evidence, or worded as future work, blocks the deploy.
- **Demo links**: column U (`demo_url`) of a `projeto` row.

## Languages (EN / PT)

Every page carries both languages inline; English is visible by default and the `EN | PT` toggle switches without a reload (spec `specs/i18n-pt-en`, ADR-18..21).

- `?lang=pt` opens a page in Portuguese; the choice is remembered in the browser. Without JavaScript the page shows English only.
- Sheet text: columns P (`nome_pt`) and Q (`descricao_pt`) of the `Publico` tab. An empty cell falls back to English and shows up as a warning in the publish job summary; it never blocks the publish.
- Repository text: `config/strings.yaml` (UI strings, same keys in both languages), the `pt:` block of `config/site.yaml`, and `content/*.pt.md` next to each English file.
- The leak scan covers both languages. The only script a deploy may contain is `lang.js`, loaded with `<script src="lang.js" defer>`; any other script, inline script or event handler blocks the deploy, and a CSP meta tag allows scripts only from the site itself (ADR-19).

The site follows the system light/dark theme with CSS alone; a button next to `EN | PT` forces light or dark and the choice is remembered in the browser (spec `specs/theme-toggle`, ADR-34..36).

- Every color in `static/style.css` is a variable: dark values on `:root`, the light set in two identical blocks (system light, and `data-theme="light"`). `tests/test_style.py` checks that no color is written outside them and that text and status colors reach WCAG AA in both themes.
- Without JavaScript the page follows the system theme and the button is hidden.
- Each architecture diagram needs a light variant next to it, `static/diagrams/<name>-light.svg`, exported with Archify (`export-svg.mjs <finalize html> <name>-light.svg light`). Pages show it through `<picture>`; without the light file the dark diagram is shown in both themes.

## Link preview

Every page has `og:image` and `twitter:card` tags pointing to `og-image.png`, a 1200×627 card (spec `specs/link-preview`, ADR-38). Its text lives in `static/og/og-image.svg`; after changing it, run `python scripts/og_image.py` (needs Playwright with Chromium installed locally) and commit the new PNG and `static/og/og-image.svg.sha256`, otherwise CI fails. The PNG is the only binary file a deploy may contain, and the leak scan rejects it if it carries text or EXIF metadata.

## Maintenance

GitHub disables scheduled workflows in public repositories after 60 days without repository activity. A publish commits the snapshot only when the published data changes, so if the sheet has not changed for about 50 days, push a commit to keep the schedule alive (re-enable the workflow in the Actions tab if GitHub already disabled it). If publishing has been failing for weeks, fix the cause and run the publish workflow manually from the **Actions** tab (`workflow_dispatch`).

## Leak protection

Nothing reaches the site unless it passes three independent layers (design ADR-09):

| Layer | Command | When |
|---|---|---|
| Pre-deploy scan of every rendered file | `roadmap build` | every publish; blocks the deploy |
| Live-site crawl | `roadmap audit-live` | daily and after every publish (`audit.yml`) |
| Repository + full git history | `roadmap audit-repo` | daily and after every publish |

The scanner is evaluated against a labelled suite (`roadmap eval-leaks`, `evals/leak_cases.yaml`): forbidden terms and their obfuscations (tag splitting, HTML entities, zero-width and fullwidth characters), secrets, personal data, private vocabulary, links, scripts other than the language toggle, and false-positive guards.
