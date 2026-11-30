# roadmap-site

roadmap-site is a public static site that shows a study roadmap from **Senior Data Engineer** to **AI Data Engineer**: competencies, courses, projects, weekly study hours and the cases behind each project.

The content is generated once a day from a private Google Sheet by a Python pipeline. The pipeline reads only the ranges it is allowed to read, validates them, keeps only the rows explicitly marked for publication, writes a JSON snapshot and renders a static HTML site with Jinja2, in English and Brazilian Portuguese on the same page. The only script is a small language toggle (`static/lang.js`). The site is published with GitHub Pages.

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
        V -- ok --> T[transform<br/>allowlist + aggregates]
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
roadmap build --source fixture --fixture tests/fixtures/valid.json --config tests/fixtures/site.yaml --guardrails tests/fixtures/guardrails.yaml --content tests/fixtures/content --out dist --today 2027-02-01
```

The generated site is written to `dist/`. Open `dist/index.html` in a browser.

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

## Languages (EN / PT)

Every page carries both languages inline; English is visible by default and the `EN | PT` toggle switches without a reload (spec `specs/i18n-pt-en`, ADR-18..21).

- `?lang=pt` opens a page in Portuguese; the choice is remembered in the browser. Without JavaScript the page shows English only.
- Sheet text: columns P (`nome_pt`) and Q (`descricao_pt`) of the `Publico` tab. An empty cell falls back to English and shows up as a warning in the publish job summary; it never blocks the publish.
- Repository text: `config/strings.yaml` (UI strings, same keys in both languages), the `pt:` block of `config/site.yaml`, and `content/*.pt.md` next to each English file.
- The leak scan covers both languages. The only script a deploy may contain is `lang.js`, loaded with `<script src="lang.js" defer>`; any other script, inline script or event handler blocks the deploy, and a CSP meta tag allows scripts only from the site itself (ADR-19).

## Maintenance

GitHub disables scheduled workflows in public repositories after 60 days without repository activity. The daily snapshot commits count as activity, but only when the published content changes. If the snapshot has not changed for about 50 days, run the publish workflow manually from the **Actions** tab (`workflow_dispatch`) to keep the daily schedule alive.

## Status

Work in progress.

## Leak protection

Nothing reaches the site unless it passes three independent layers (design ADR-09):

| Layer | Command | When |
|---|---|---|
| Pre-deploy scan of every rendered file | `roadmap build` | every publish; blocks the deploy |
| Live-site crawl | `roadmap audit-live` | daily and after every publish (`audit.yml`) |
| Repository + full git history | `roadmap audit-repo` | daily and after every publish |

The scanner is evaluated against a labelled suite (`roadmap eval-leaks`, `evals/leak_cases.yaml`): forbidden terms and their obfuscations (tag splitting, HTML entities, zero-width and fullwidth characters), secrets, personal data, private vocabulary, links, scripts other than the language toggle, and false-positive guards.
