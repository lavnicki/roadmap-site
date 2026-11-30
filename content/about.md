This site is a small data platform in its own right: a scheduled pipeline reads a private Google Sheet, validates it, keeps only what is marked public and deploys a static page. The rest of this section is what a platform team would check before trusting it.

### Least privilege

The pipeline reads the sheet through a service account that has no roles in the cloud project and only Viewer access to that one sheet, and it asks only for the ranges it needs. There is no stored key: each run exchanges a GitHub OIDC token for a short-lived credential that Google accepts only from this repository's main branch. Identifiers and the list of forbidden terms live in GitHub Secrets. The cloud side is Terraform, with a plan on every pull request and an apply only after I approve it. The deploy count on top comes from the workflow's own read-only token.

### Gates before release

Every run validates the schema and the data quality of the sheet (dates, hours, statuses, references between rows and a reconciliation against the sheet's own totals). The `Publico` tab works as an allowlist: nothing is shown unless a row is marked for publication. Every rendered page, in both languages, is then scanned for forbidden terms, secret-like strings, personal data, scripts and links to non-allowed sites. No number on the site is typed by hand: counts are placeholders filled from their sources at build time, and a typed count fails the build.

### Fail-closed deploy and rollback

Any finding at any gate stops the run before the deploy. The previous version stays online, the snapshot is not updated and GitHub reports the failure to me, so the site is never half-updated. Rolling back is the default outcome of a failed run, not a manual step.

### Post-deploy audit

An independent job crawls the live site and scans the repository and its full git history every day and after every publish, with the same scanner. A leak that slipped past the build would show up there.

### Testing the guardrail

The leak scanner is evaluated like a model. A labeled suite of {leak_cases} cases covers forbidden terms hidden with case changes, invisible characters, HTML entities or split tags, fake secrets and personal data, unsafe SVG and disallowed scripts, plus clean texts that must not be flagged. The last build measured {leak_precision} precision and {leak_recall} recall, and CI requires both at 100%. The suite runs next to {site_tests} automated tests, including end-to-end canaries planted in every private column of the sheet.

### Change management

Every change follows the same path: acceptance criterion, ADR, task, code and test. Specs, designs with their ADRs and task lists live in the repository under `specs/`; {tasks_since_launch} tasks have been delivered this way since launch. Tasks are written to be self-contained and tagged by complexity, so AI coding agents on cheaper models implement the routine ones, while design, security-sensitive work and every review stay on the strongest model.

### Observability

The footer shows when the site was last deployed and when its data last changed. Because a failed run never deploys, a deploy date that stops moving means the runs are being blocked. Each run also writes a job summary with row counts, issues by rule and warnings.
