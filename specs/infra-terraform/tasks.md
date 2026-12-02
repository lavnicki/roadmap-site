# infra-terraform — Tasks

> Status: Phase 4, 2026-11-28. Order: T1 → T2 → T3 → (T4 ∥ T5) → T6 → T7 → T8. Estimated total: ~8 h.
> "manual" = done by the owner, guided by the main session; nothing is run against GCP or GitHub settings without the owner.

- [x] **T1 Terraform root `infra/`** — covers [R1, R2, R3, R4] — tier: strong — follow: ADR-13, ADR-15, ADR-16, ADR-17
  - files (create): `infra/versions.tf`, `variables.tf`, `apis.tf`, `state.tf`, `wif.tf`, `service_accounts.tf`, `iam.tf`, `imports.tf`, `outputs.tf`, `terraform.tfvars.example`, `.terraform.lock.hcl`; (change) `.gitignore`
  - inputs/outputs: exactly the resources, variables, attribute mapping and condition, bindings and roles in `design.md` (Components → Resources / Federation / Roles; Data model). `versions.tf`: `required_version = ">= 1.9"`, provider `hashicorp/google` pinned to the latest major available at implementation time (`~> X.0`), `backend "gcs" {}` with no arguments (partial config). `imports.tf`: `import { to = google_service_account.reader  id = "projects/${var.project_id}/serviceAccounts/${var.reader_sa_account_id}@${var.project_id}.iam.gserviceaccount.com" }` and `import { to = google_project_service.this["sheets.googleapis.com"]  id = "${var.project_id}/sheets.googleapis.com" }`. All outputs `sensitive = true`. `terraform.tfvars.example` holds placeholders only (`"<project-id>"` etc.).
  - `.gitignore` gains: `infra/.terraform/`, `infra/terraform.tfvars`, `infra/*.tfstate*`, `infra/tfplan`, `infra/backend_override.tf`, `gha-creds-*.json`
  - do not touch: `src/`, workflows, the sheet. No `*_iam_policy` or `*_iam_binding` resources. No real project id, number or email in any file.
  - done when: `terraform fmt -check -recursive infra` and `terraform -chdir=infra init -backend=false && terraform -chdir=infra validate` pass; `roadmap audit-repo` passes (FORBIDDEN_TERMS set locally) — test: those three commands

- [x] **T2 Bootstrap runbook and one-time bootstrap** — covers [R1, R2] — tier: strong (manual, owner + main session) — depends on T1 — follow: ADR-13
  - files (create): `docs/infra-bootstrap.md` with steps 1–9 from `design.md` (Bootstrap, cutover and rollback) and the secrets table from the Data model section, placeholders only
  - steps: the owner enables billing and a US$1 budget alert, creates the `infra` environment (owner as required reviewer), fills in `infra/terraform.tfvars`, runs the local apply with `backend_override.tf`, migrates the state, confirms `terraform plan` = no changes, creates all GitHub secrets listed in `design.md`
  - do not touch: the existing `GOOGLE_SA_JSON` secret and the existing key (they stay until T7)
  - done when: the state is in the bucket (`gsutil ls gs://<bucket>/` shows `default.tfstate`), plan shows no changes, the sheet still opens for the reader SA (the email did not change) — test: `terraform -chdir=infra plan -detailed-exitcode` returns 0

- [x] **T3 `infra.yml` + plan summary script** — covers [R4, R5] — tier: strong — depends on T2 — follow: ADR-14, ADR-16, ADR-17
  - files (create): `.github/workflows/infra.yml`, `infra/scripts/plan_summary.py` (implemented in Python, see design), `tests/fixtures/plan.json` (synthetic `terraform show -json` output: `resource_changes[].address` and `.change.actions` only; no emails, project numbers or provider resource names, which `audit-repo` would flag). `plan_summary.sh` is bash + jq; input: path to a plan file; output to stdout: one line per resource change `<symbol> <address>` with symbols `+`, `~`, `-`, `-/+`, then `Plan: N to add, N to change, N to destroy.`; never prints attribute values)
  - inputs/outputs: jobs, triggers, permissions, conditions, concurrency, secrets and output suppression exactly as in `design.md` (Flow → `infra.yml`). The PR comment starts with `<!-- infra-plan -->` and is updated in place (find the existing comment through `gh api` and PATCH it, else create it). Actions pinned to major tags (`actions/checkout@v4`, `google-github-actions/auth@v2`, `hashicorp/setup-terraform@v3` with `terraform_wrapper: false`).
  - do not touch: `publish.yml`, `audit.yml`, `ci.yml`
  - done when: (1) a test PR that adds a label to the bucket shows the comment with `~ google_storage_bucket.tfstate` and no identifiers in the comment or the log; (2) merging it waits for approval and then applies; (3) `plan_summary.sh` on a fixture plan JSON prints only the expected lines — test: `bash infra/scripts/plan_summary.sh --json tests/fixtures/plan.json` (add a `--json` mode that reads `terraform show -json` output directly, plus a small fixture) and the test PR. If the first plan fails for permissions, adjust tf_plan roles in `iam.tf` and record it in ADR-16.

- [x] **T4 Keyless auth in the code and runtime literals** — covers [R3, R5] — tier: standard — depends on T1 — [parallel with T5]
  - files (change): `src/roadmap/extract.py`, `src/roadmap/cli.py`, `src/roadmap/leakscan.py`, `evals/leak_cases.yaml`, `tests/test_extract.py`, `tests/test_cli.py`, `tests/test_canary.py`, and `tests/test_leak_evals.py` / `diagrams/roadmap-site.architecture.json` only if the eval count assertion (T28) changes
  - inputs/outputs: `fetch_raw(sheet_id: str) -> RawSheets` uses `credentials, _ = google.auth.default(scopes=SCOPES)`; remove `load_sa_from_env` and its import from `cli.py` (line ~19) and the call at line ~179 becomes `fetch_raw(os.environ["SHEET_ID"])`. `_runtime_literals()` returns, from env: `SHEET_ID`, `READER_SA_EMAIL`, `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_WIF_PROVIDER` (kept only when len ≥ 8); no JSON parsing. `leakscan.py` adds to the secret-like patterns `"workload identity provider": re.compile(r"projects/\d+/locations/global/workloadIdentityPools/")`. `evals/leak_cases.yaml` adds at least 2 positive cases (a provider name in text and in an HTML attribute) and 1 false-positive guard (the word "workloadIdentityPools" alone).
  - follow: ADR-15, ADR-17, ADR-09; messages name only *where* and *what kind*, never the value
  - do not touch: workflows, `infra/`, templates
  - done when: tests mock `google.auth.default` and assert the scopes; the canary test proves that `GCP_PROJECT_NUMBER` in a page blocks the build without printing it; the full suite and evals pass — test: `ruff check . && pytest -q && roadmap eval-leaks`

- [x] **T5 Site workflows use WIF** — covers [R3, R5] — tier: standard — depends on T2 — [parallel with T4]
  - files (change): `.github/workflows/publish.yml` (build job only), `.github/workflows/audit.yml`
  - inputs/outputs: add `id-token: write` to the job permissions (publish build job: `contents: write, id-token: write`; audit: `contents: read, id-token: write`); add the `google-github-actions/auth@v2` step from `design.md` right after `actions/checkout`; in every step env replace `GOOGLE_SA_JSON` with `READER_SA_EMAIL`, `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_WIF_PROVIDER` (all from `secrets.*`)
  - do not touch: the deploy job, `ci.yml`, the `git add data/published.json` step (it must keep adding only that file)
  - done when: merged together with T4 in one PR; a manual `publish` run and the triggered `audit` run are green — test: `workflow_dispatch` of `publish`, then check both runs

- [x] **T6 "How this site works" and README** — covers [R6] — tier: light — depends on T5
  - files (change): `templates/partials/how_it_works.html` (new first `<li class="dag-node">`: step `provision`, label `Terraform`, small text `keyless OIDC, plan on PR`), `content/about.md` (one short paragraph: infra as code, keyless auth, plan/apply with approval; no identifiers, no numbers that age), `README.md` (Publishing setup: replace the `GOOGLE_SA_JSON` row with the new secrets and a link to `docs/infra-bootstrap.md`; mermaid gets a `provision` node), `diagrams/roadmap-site.architecture.json` (add the Terraform/WIF node), `static/diagrams/roadmap-site.svg` (re-export; manual by the owner if Archify needs it), `tests/test_render.py` (assert the `provision` node)
  - do not touch: other templates, `src/`
  - done when: render test passes and the live audit is clean — test: `pytest tests/test_render.py -k provision && roadmap audit-live`

- [x] **T7 Cutover: delete the key and the old secret** — covers [R3, success metric 2] — tier: strong (manual, owner) — depends on 3 green days after T5
  - steps: `gcloud iam service-accounts keys list --iam-account=<reader> --managed-by=user` → delete each key; delete the `GOOGLE_SA_JSON` repository secret; update `docs/infra-bootstrap.md` if the steps differed
  - done when: `keys list --managed-by=user` returns nothing; the next scheduled publish and audit are green
  - result (2026-12-02): keyless publish green on 4 days (2026-11-29 to 12-02); the reader SA's only user-managed key (created 2026-11-27) and the `GOOGLE_SA_JSON` secret deleted; `keys list --managed-by=user` is empty for all three service accounts; a publish and its audit right after the deletion were green. Steps matched `docs/infra-bootstrap.md` (no change). The next scheduled run is checked in T8.

- [ ] **T8 Final check against the success metric** — covers [all] — tier: strong (main session) — depends on T7
  - steps: confirm metrics 1–5 in `spec.md`; run `terraform -chdir=infra plan -detailed-exitcode` (0); `roadmap audit-repo --strict-authors`; tick the tasks; record any role change in ADR-16
  - done when: all five metrics are met and recorded in a short note at the top of `design.md` (Status line)

- [x] **T9 Re-export the architecture SVG with Archify** — covers [R6] — tier: light (manual, owner: Archify is not installed on every machine) — follow: ADR-12
  - files: `static/diagrams/roadmap-site.svg` (export of `diagrams/roadmap-site.architecture.json`, already updated with `oidc`, `wif`, `terraform`, `tfstate`, the Google Cloud region and the IaC card)
  - do not touch: the JSON source, other diagrams
  - done when: the SVG shows the new nodes, keeps the `71 cases` text, and the leak scan passes — test: `pytest tests/test_leak_evals.py -k counts tests/test_leakscan.py` and `roadmap audit-live` after publish
  - result (2026-11-29): exported with Archify 3.3.2 (`export-svg architecture ... --theme dark|light --preset classic --quality showcase`); the layout is now 870×1268, so the `<img>` size in `how_it_works.html` changed too. The light export is `docs/assets/roadmap-site-light.svg`, used by the README `<picture>`.
