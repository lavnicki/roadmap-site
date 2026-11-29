# infra-terraform — Design

> Status: implemented up to T6, 2026-11-29 (bootstrap applied; tf-plan roles verified by an impersonated plan). T7/T8 pending the 3-day cutover window.
> Original status: Phase 3, 2026-11-28. Implements `spec.md` (R1–R6). ADR numbering continues from `specs/roadmap-site/design.md` (ADR-01..12).

## Overview

```mermaid
flowchart LR
    subgraph GH["GitHub (public repo lavnicki/roadmap-site)"]
        PR[PR touching infra/] --> ST[static: fmt + validate<br/>no credentials]
        PR --> PL[plan job<br/>same-repo PRs only]
        M[merge to main] --> AP[apply job<br/>environment: infra<br/>owner approval]
        PUB[publish / audit<br/>schedule on main]
    end
    subgraph GCP["Google Cloud project (existing, manual)"]
        WIF[Workload Identity Pool + OIDC provider<br/>condition: repository_id + owner_id]
        SP[tf-plan SA<br/>viewer + securityReviewer]
        SA[tf-apply SA<br/>IAM / WIF / APIs / bucket]
        SR[reader SA<br/>no project roles]
        B[(GCS state bucket<br/>versioned, private, prevent_destroy)]
    end
    SHEET[Private Google Sheet<br/>shared as Viewer with reader SA]
    PL -- OIDC token --> WIF -- impersonate --> SP
    AP -- OIDC token --> WIF -- impersonate --> SA
    PUB -- OIDC token --> WIF -- impersonate --> SR
    SP & SA -- state + lock --> B
    SR -- spreadsheets.readonly --> SHEET
    OWNER[Owner laptop<br/>ADC + impersonation] -. bootstrap / local build .-> B & SR
```

All Google resources live in one Terraform root, `infra/`. The project itself, billing and the budget alert stay manual. GitHub settings (secrets, environments, Pages) stay manual.

## Components

```
infra/
├── versions.tf          # required_version, google provider pin, backend "gcs" {} (partial config)
├── variables.tf         # project_id, project_number, region, github_* ids, owner_member, reader_sa_account_id, state_bucket_name
├── apis.tf              # google_project_service x N (disable_on_destroy = false)
├── state.tf             # google_storage_bucket.tfstate (+ lifecycle prevent_destroy)
├── wif.tf               # pool, provider, attribute mapping and condition
├── service_accounts.tf  # reader (imported), tf_plan, tf_apply + workloadIdentityUser bindings
├── iam.tf               # project and bucket role bindings for tf_plan / tf_apply; owner TokenCreator on reader
├── imports.tf           # import blocks (reader SA, Sheets API)
├── outputs.tf           # names only, all marked sensitive = true
├── terraform.tfvars.example   # placeholders, committed
└── .terraform.lock.hcl  # committed
.github/workflows/infra.yml     # static + plan (PR) + apply (main, environment infra)
.github/workflows/publish.yml   # changed: google-github-actions/auth
.github/workflows/audit.yml     # changed: google-github-actions/auth
src/roadmap/extract.py          # changed: google.auth.default()
src/roadmap/cli.py              # changed: runtime literals from env, no JSON key
src/roadmap/leakscan.py         # new pattern: workload identity provider resource names
docs/infra-bootstrap.md         # runbook: bootstrap, cutover, rollback, local build
```

### Resources

| Resource | Address | Notes |
|---|---|---|
| APIs | `google_project_service.this["<api>"]` | `iam`, `iamcredentials`, `sts`, `sheets`, `storage`, `cloudresourcemanager`, `serviceusage`. `disable_on_destroy = false`. `sheets` imported. |
| State bucket | `google_storage_bucket.tfstate` | `var.state_bucket_name`, `location = var.region` (default `us-central1`, free tier), `uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, `versioning { enabled = true }`, lifecycle: delete noncurrent versions beyond 10, `force_destroy = false`, `lifecycle { prevent_destroy = true }`. |
| Pool | `google_iam_workload_identity_pool.github` | id `github`. |
| Provider | `google_iam_workload_identity_pool_provider.github` | id `roadmap-site`; issuer `https://token.actions.githubusercontent.com`; mapping below. |
| Reader SA | `google_service_account.reader` | **imported**; `account_id = var.reader_sa_account_id`; no project roles. |
| Plan SA | `google_service_account.tf_plan` | `account_id = "tf-plan"`. |
| Apply SA | `google_service_account.tf_apply` | `account_id = "tf-apply"`. |

### Federation (ADR-15)

```hcl
attribute_mapping = {
  "google.subject"             = "assertion.sub"
  "attribute.repository"       = "assertion.repository"
  "attribute.repository_id"    = "assertion.repository_id"
  "attribute.repository_owner_id" = "assertion.repository_owner_id"
  "attribute.ref"              = "assertion.ref"
}
attribute_condition = "assertion.repository_id == \"${var.github_repository_id}\" && assertion.repository_owner_id == \"${var.github_owner_id}\""
```

`roles/iam.workloadIdentityUser` bindings (on each SA):

| SA | Member | Who matches |
|---|---|---|
| reader | `principal://iam.googleapis.com/<pool name>/subject/repo:<owner>@<owner_id>/<repo>@<repo_id>:ref:refs/heads/main` | jobs on `main` without an environment (`publish` build job, `audit`) |
| tf_plan | `principalSet://iam.googleapis.com/projects/${var.project_number}/locations/global/workloadIdentityPools/github/attribute.repository/${var.github_repository}` | any job of this repo (PRs) |
| tf_apply | `principal://.../subject/repo:<owner>@<owner_id>/<repo>@<repo_id>:environment:infra` | only jobs in the `infra` environment |

Fork PRs never get an OIDC token (GitHub does not grant `id-token: write` to fork PRs), and the provider condition pins the numeric ids, so a repository recreated with the same name does not match.

### Roles (ADR-16)

| Identity | Role | Scope |
|---|---|---|
| reader | none | — (sheet shared as Viewer, outside Terraform) |
| owner (`var.owner_member`, e.g. `user:…`) | `roles/iam.serviceAccountTokenCreator` | reader SA (local build) and tf_plan SA (local detailed plan, ADR-17). Project Owner does not include `getAccessToken`, found in T3. |
| tf_plan | `roles/viewer`, `roles/iam.securityReviewer` | project |
| tf_plan | `roles/storage.objectAdmin` | state bucket (state lock is an object write) |
| tf_apply | `roles/iam.serviceAccountAdmin`, `roles/iam.workloadIdentityPoolAdmin`, `roles/serviceusage.serviceUsageAdmin`, `roles/resourcemanager.projectIamAdmin` | project |
| tf_apply | `roles/storage.admin` | state bucket |

Use `google_project_iam_member` / `google_service_account_iam_member` / `google_storage_bucket_iam_member` (additive), never `*_iam_policy` or `*_iam_binding` (authoritative). Those would remove the owner's manual grants.

## Data model

Not applicable (no data changes). Inputs are variables:

| Variable | Type | Source in CI | Source locally |
|---|---|---|---|
| `project_id` | string | secret `GCP_PROJECT_ID` → `TF_VAR_project_id` | `infra/terraform.tfvars` (git-ignored) |
| `region` | string, default `us-central1` | default | default |
| `state_bucket_name` | string | secret `TF_STATE_BUCKET` | tfvars |
| `reader_sa_account_id` | string | secret `READER_SA_ACCOUNT_ID` | tfvars |
| `reader_sa_display_name` | string (current value, so the import shows no diff) | secret `READER_SA_DISPLAY_NAME` | tfvars |
| `github_repository` | string, default `lavnicki/roadmap-site` | default | default |
| `github_repository_id` | string | secret `GH_REPOSITORY_ID` | tfvars |
| `github_owner_id` | string | secret `GH_OWNER_ID` | tfvars |
| `owner_member` | string (`user:<email>`) | secret `OWNER_MEMBER` | tfvars |

The project number is not a Terraform variable: the WIF members are built from the pool's `name` attribute (`projects/<number>/locations/global/workloadIdentityPools/github`). It is still a secret (`GCP_PROJECT_NUMBER`) for the leak scanner's runtime literals. The values for the secrets come from `terraform output -raw <name>` (all outputs are sensitive).

New GitHub secrets for the site workflows: `GCP_WIF_PROVIDER` (full provider resource name), `READER_SA_EMAIL`, `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`; for `infra.yml`: `TF_PLAN_SA_EMAIL`, `TF_APPLY_SA_EMAIL` plus the TF_VAR secrets above. Secrets are used instead of variables because the Actions log prints the step `env:` block with variable values but masks secrets (ADR-17). `SHEET_ID` and `FORBIDDEN_TERMS` do not change.

## Flow and orchestration

### `infra.yml`

- Triggers: `pull_request` and `push` to `main` with `paths: [infra/**, .github/workflows/infra.yml]`; `workflow_dispatch`.
- `permissions: {}` at top level. Each job asks for what it needs.
- `concurrency: { group: infra, cancel-in-progress: false }`.
- Terraform via `hashicorp/setup-terraform@v3` with a pinned version and `terraform_wrapper: false`, so the wrapper does not echo stdout into the log.

| Job | When | Permissions | Steps |
|---|---|---|---|
| `static` | always | `contents: read` | `terraform fmt -check -recursive infra`, `terraform -chdir=infra init -backend=false`, `terraform -chdir=infra validate` |
| `plan` | `pull_request` and `head.repo.full_name == github.repository` | `contents: read`, `id-token: write`, `pull-requests: write` | auth as tf_plan → `init -backend-config="bucket=$TF_STATE_BUCKET"` → `plan -out=tfplan -input=false -no-color -lock-timeout=60s > /dev/null 2>&1` → `infra/scripts/plan_summary.py` → create or update one PR comment that starts with the marker `<!-- infra-plan -->` |
| `apply` | `push` to `main` or `workflow_dispatch` on `main` | `contents: read`, `id-token: write` | `environment: infra` (owner approval) → auth as tf_apply → init → plan to `tfplan` (output suppressed) → summary to `$GITHUB_STEP_SUMMARY` → `apply -input=false tfplan > /dev/null 2>&1` → "apply: succeeded/failed" |

Apply re-plans after approval instead of reusing the PR's plan (ADR-14). The approval screen links to the run, and the owner reads the PR comment before approving.

`infra/scripts/plan_summary.py` (stdlib only, tested by `tests/test_plan_summary.py`; replaced the planned bash + jq script because jq is not on the owner's machine): `terraform show -json tfplan | python3 infra/scripts/plan_summary.py` → lines `+ create|~ update|- delete|-/+ replace <address>`, plus a `Plan: N to add, N to change, N to destroy` line. **Addresses only**, never attribute values. When plan fails, the job prints only `plan failed: run it locally (see docs/infra-bootstrap.md)` and exits 1. The stderr is not shown, because it may contain identifiers.

### Site workflows (`publish.yml` build job, `audit.yml`)

Add `id-token: write` to the job permissions. After `actions/checkout`, add:

```yaml
- uses: google-github-actions/auth@v2
  with:
    workload_identity_provider: ${{ secrets.GCP_WIF_PROVIDER }}
    service_account: ${{ secrets.READER_SA_EMAIL }}
```

This writes `gha-creds-*.json` into the workspace and sets `GOOGLE_APPLICATION_CREDENTIALS`. The env drops `GOOGLE_SA_JSON` and gains `READER_SA_EMAIL`, `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER` (runtime literals, R5).

### Code

- `extract.fetch_raw(sheet_id: str) -> RawSheets`: `credentials, _ = google.auth.default(scopes=SCOPES)`. `load_sa_from_env` is removed.
- `cli._runtime_literals()` returns `SHEET_ID`, `READER_SA_EMAIL`, `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER`, `GCP_WIF_PROVIDER` from env (each ≥ 8 chars; the project number is 12 digits). JSON parsing is removed.
- `leakscan` gains the pattern `"workload identity provider": projects/\d+/locations/global/workloadIdentityPools/` plus eval cases.

### Bootstrap, cutover and rollback (ADR-13) — `docs/infra-bootstrap.md`

1. Manual: enable billing, create a US$1 budget alert, create the `infra` environment with the owner as required reviewer.
2. `gcloud auth application-default login` (owner, project Owner). Copy `terraform.tfvars.example` to `terraform.tfvars` and fill it in.
3. Create the git-ignored `infra/backend_override.tf` with `terraform { backend "local" {} }` (an override file replaces the `gcs` backend for this run) → `terraform init` → `terraform apply`. This imports the reader SA and Sheets, and creates the bucket, the pool and the CI SAs.
4. Delete `backend_override.tf` → `terraform init -migrate-state -backend-config="bucket=<name>"` → answer yes → `terraform plan` shows no changes → delete the local `terraform.tfstate*`.
5. Create the GitHub secrets (table above).
6. Merge the code and workflow change → run `publish` manually → `audit` runs after it.
7. After 3 green days: `gcloud iam service-accounts keys list/delete` for the reader SA; delete the `GOOGLE_SA_JSON` secret.
8. Rollback (before step 7, or with a new key after it): revert the workflow PR and restore the secret.
9. Local build against the real sheet: `gcloud auth application-default login --impersonate-service-account=<reader email>` then `roadmap build --source sheets ...`.

## Quality and observability

- Static checks on every PR (no credentials). Plan on same-repo PRs. Failures surface as a red check plus GitHub's failure email (as today, R7 of the site spec).
- Drift: no scheduled plan (cost and noise). Success metric 4 is checked once by hand. A drift check is listed under Risks as a possible follow-up.
- Code tests: `tests/test_extract.py` (ADC mocked), `tests/test_cli.py` and `tests/test_canary.py` (literals from the new env vars), leak eval cases for provider names. The existing suite stays green.

## Security and governance

- No user-managed key anywhere after step 7. Tokens are short-lived (1 h default).
- Trust is pinned by numeric ids. Each SA accepts only its own subject (reader: `main`; apply: environment `infra`; plan: this repo).
- The apply SA can grant itself roles (`projectIamAdmin`). This is inherent to an identity that manages IAM. Mitigations: environment approval, the subject pin, and additive `*_iam_member` only (ADR-16).
- Public surfaces: no identifiers in files (tfvars git-ignored, `terraform.tfvars.example` with placeholders), secrets masked in logs, plan output reduced to addresses, outputs marked `sensitive`. `.gitignore` gains `infra/.terraform/`, `infra/terraform.tfvars`, `infra/*.tfstate*`, `infra/tfplan`, `infra/backend_override.tf`, `gha-creds-*.json`.
- `audit-repo` scans only tracked files (`git ls-files`) plus history, so the credentials file the auth action writes is not scanned. It is git-ignored anyway.

## Cost estimate

| Item | Cost |
|---|---|
| GCS bucket, regional `us-central1`, < 1 MB with 10 versions | US$0 (free tier: 5 GB-month) |
| IAM, WIF, STS, Sheets API | US$0 |
| GitHub Actions (public repo) | US$0 |
| Budget alert | US$1/month threshold, alert only |

Effort: about 8 h (see `tasks.md`).

## ADRs

### ADR-13: One Terraform root, local first apply, then state migration
- **Context:** The state bucket, the federation and the CI identities must exist before CI can run Terraform (chicken and egg).
- **Options:** (a) one root: first apply from the laptop with local state, then `init -migrate-state` into the bucket that root created; (b) two roots, `bootstrap/` (local state, laptop only) and `infra/` (CI); (c) bucket created with `gcloud`, everything else in Terraform.
- **Decision:** (a). The bucket has `prevent_destroy`.
- **Consequences:** less code and one state. The root manages its own backend bucket, so a careless destroy is blocked only by `prevent_destroy`. The first apply depends on the owner's credentials. This is documented in the runbook.

### ADR-14: Plan on PR, re-plan and apply on merge behind an environment
- **Context:** Infra changes must be reviewed before they reach the cloud. There is a single maintainer.
- **Options:** (a) apply a saved plan artifact from the PR; (b) re-plan on `main` after approval and apply that plan; (c) apply from the laptop only.
- **Decision:** (b), with `environment: infra` requiring the owner's approval.
- **Consequences:** simple, no artifact handling. The applied plan can differ from the reviewed one if something changed in between. That is acceptable with one maintainer and no concurrent infra PRs (`concurrency: infra`).

### ADR-15: Keyless auth with Workload Identity Federation and service-account impersonation
- **Context:** The JSON key in `GOOGLE_SA_JSON` is long-lived. The Sheets API authorizes by sharing the sheet with an email, so a direct WIF principal (no email) cannot be granted access.
- **Options:** (a) keep the key and rotate it; (b) WIF with direct resource access; (c) WIF with impersonation of the existing reader SA.
- **Decision:** (c). The provider condition pins `repository_id` and `repository_owner_id`. Each SA trusts only its own subject. Locally: ADC with `--impersonate-service-account`.
- **Consequences:** no key to leak or rotate. The code switches to `google.auth.default()`. *Found at cutover (2026-11-29):* this repository uses GitHub's **immutable OIDC subject** (`repo:<owner>@<owner_id>/<repo>@<repo_id>:...`, see `gh api repos/OWNER/REPO/actions/oidc/customization/sub`), so the subject-based bindings are built from the numeric ids (`wif.tf`). The first publish failed with `RefreshError` until the fixed bindings were applied from the owner's machine (CI could not fix itself: `tf-apply` had the same wrong subject) and IAM propagated (~5 min). Keys are deleted only after 3 green days. Rollback is a new key plus a revert.

### ADR-16: Two CI identities with least privilege, additive IAM only
- **Context:** One identity would give every PR branch write access to IAM.
- **Options:** (a) one SA for plan and apply; (b) `tf-plan` (read-only plus state lock) and `tf-apply` (IAM, WIF, APIs, bucket), the latter usable only from the `infra` environment.
- **Decision:** (b). Only `*_iam_member` resources.
- **Consequences:** about 1 h more. A PR can never change cloud state. The apply SA can still escalate its own privileges (inherent), and the approval gate is the control.

### ADR-17: Public repository — only plan summaries are published, identifiers live in secrets
- **Context:** In a public repository, Actions logs and PR comments are public. Plan output shows the project id and number and service-account emails. The step `env:` block is printed with GitHub variable values (unmasked).
- **Options:** (a) full plan in the PR comment, identifiers in variables; (b) plan summary (counts plus addresses) only, identifiers in secrets, detailed plan reviewed locally.
- **Decision:** (b), consistent with ADR-09 (defense in depth against leaks). The runtime literals and a provider-name pattern extend the leak scanner.
- **Consequences:** a less detailed review on GitHub. The owner runs `terraform plan` locally (impersonating `tf-plan`) when a change needs a closer look. Plan errors are not printed in CI.

## Risks

| Risk | Mitigation | Owner |
|---|---|---|
| Cutover breaks the daily publish | Key kept for 3 days; rollback = revert + secret | owner (T7) |
| tf_plan lacks a permission | Adjust roles in T3 on the first plan; record it in ADR-16 | main session |
| Identifier leaks in a log via an error message | `> /dev/null 2>&1` plus a generic message; secrets masked; `audit-live` | main session (T4) |
| Drift from manual console changes | Success metric 4 once; optional scheduled plan later | owner |
| Apply SA privilege escalation | Environment approval, subject pin, additive IAM | owner |
| Billing surprise | US$1 budget alert; free-tier region | owner (T2) |
