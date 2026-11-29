# Infrastructure bootstrap, cutover and rollback

One-time steps for `infra/` (design: [`specs/infra-terraform/design.md`](../specs/infra-terraform/design.md), ADR-13 to ADR-17). Placeholders only: this file is public. Real values live in the git-ignored `infra/terraform.tfvars` and in GitHub secrets.

## Prerequisites (manual, outside Terraform)

1. A Google Cloud project with **billing enabled** (full account, not only the free trial: when a trial ends without an upgrade, the state bucket stops working) and a **budget alert** (R$5 / US$1, 50/90/100% actual and 100% forecasted).
2. Your Google account has **Owner** on the project.
3. The GitHub environment `infra`: required reviewer = owner, "prevent self-review" off, deployment branches = `main`.
4. Tools: `gcloud`, `terraform` (≥ 1.9, CI pins the exact version in `infra.yml`), `gh`.

```bash
gcloud auth login
gcloud config set project <project-id>        # the project ID, not a number
gcloud auth application-default login         # credentials Terraform uses locally
```

## Bootstrap (ADR-13)

```bash
cd infra
cp terraform.tfvars.example terraform.tfvars  # fill in; values from the commands below
#   reader_sa_display_name: gcloud iam service-accounts describe <reader email> --format="value(displayName)"
#   github ids:             gh api repos/<owner>/<repo> --jq '.id, .owner.id'

# 1. First apply with local state (the bucket does not exist yet).
printf 'terraform {\n  backend "local" {}\n}\n' > backend_override.tf   # git-ignored
terraform init
terraform plan -out=tfplan     # expect: 2 to import (reader SA, Sheets API), 0 to change
terraform apply tfplan && rm tfplan

# 2. Move the state into the bucket this apply created.
rm backend_override.tf
terraform init -migrate-state -backend-config="bucket=<state bucket>"
terraform plan -detailed-exitcode   # exit 0 = no changes
rm -f terraform.tfstate terraform.tfstate.backup
```

From now on, every `terraform init` needs `-backend-config="bucket=<state bucket>"`.

## GitHub secrets

Set from the outputs, so the values never reach the screen:

```bash
gh secret set GCP_WIF_PROVIDER  --body "$(terraform output -raw wif_provider)"
gh secret set READER_SA_EMAIL   --body "$(terraform output -raw reader_sa_email)"
gh secret set TF_PLAN_SA_EMAIL  --body "$(terraform output -raw tf_plan_sa_email)"
gh secret set TF_APPLY_SA_EMAIL --body "$(terraform output -raw tf_apply_sa_email)"
gh secret set TF_STATE_BUCKET   --body "$(terraform output -raw state_bucket)"
gh secret set GCP_PROJECT_ID    --body "<project-id>"
gh secret set GCP_PROJECT_NUMBER --body "$(gcloud projects describe <project-id> --format='value(projectNumber)')"
# Terraform variables for CI (same values as terraform.tfvars):
gh secret set READER_SA_ACCOUNT_ID   --body "<reader account id>"
gh secret set READER_SA_DISPLAY_NAME --body "<reader display name>"
gh secret set GH_REPOSITORY_ID       --body "<repository id>"
gh secret set GH_OWNER_ID            --body "<owner id>"
gh secret set OWNER_MEMBER           --body "user:<google account>"
```

## Cutover (ADR-15)

1. Merge the PR that switches `publish.yml` / `audit.yml` to `google-github-actions/auth`.
2. Run **publish** manually (Actions → publish → Run workflow); **audit** runs after it. Both must be green.
3. Keep the old key and the `GOOGLE_SA_JSON` secret for **3 green days** (rollback path).
4. Then delete them:

```bash
gcloud iam service-accounts keys list --iam-account=<reader email> --managed-by=user
gcloud iam service-accounts keys delete <key id> --iam-account=<reader email>
gh secret delete GOOGLE_SA_JSON
gcloud iam service-accounts keys list --iam-account=<reader email> --managed-by=user   # empty
```

## Rollback

- **Before the key is deleted:** revert the workflow PR. `GOOGLE_SA_JSON` still works.
- **After:** create a new key (`gcloud iam service-accounts keys create`), store it in `GOOGLE_SA_JSON`, revert the PR, and delete the local key file. This brings back the risk this change removed, so treat it as temporary.

## Day to day

- **Change infra:** edit `infra/`, open a PR. CI posts a plan summary (addresses and actions only). Merge, then approve the `infra` deployment in Actions to apply.
- **Detailed plan** (CI never prints values, ADR-17): run it locally with the CI's read-only identity:

```bash
GOOGLE_IMPERSONATE_SERVICE_ACCOUNT=<tf-plan email> terraform plan
```

- **Local build against the real sheet:** `gcloud auth application-default login --impersonate-service-account=<reader email>`, then `roadmap build --source sheets ...`.
- **CI says "plan failed" or "apply failed":** the error is hidden on purpose. Reproduce it locally with the command above.
- **Never** run `terraform destroy`: the state bucket has `prevent_destroy`, and the reader SA is shared with the sheet.
