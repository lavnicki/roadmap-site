# Reader: created by hand before this root existed, imported in imports.tf. No project roles:
# it only reads the sheet, which is shared with its email as Viewer (outside Terraform).
resource "google_service_account" "reader" {
  project      = var.project_id
  account_id   = var.reader_sa_account_id
  display_name = var.reader_sa_display_name
}

resource "google_service_account" "tf_plan" {
  project      = var.project_id
  account_id   = "tf-plan"
  display_name = "Terraform plan (CI, read-only)"

  depends_on = [google_project_service.this]
}

resource "google_service_account" "tf_apply" {
  project      = var.project_id
  account_id   = "tf-apply"
  display_name = "Terraform apply (CI, environment infra)"

  depends_on = [google_project_service.this]
}

# Who may impersonate each service account through the federation (ADR-15, ADR-16).

resource "google_service_account_iam_member" "reader_from_main" {
  service_account_id = google_service_account.reader.name
  role               = "roles/iam.workloadIdentityUser"
  member             = local.subject_main
}

resource "google_service_account_iam_member" "tf_plan_from_repo" {
  service_account_id = google_service_account.tf_plan.name
  role               = "roles/iam.workloadIdentityUser"
  member             = local.any_job
}

resource "google_service_account_iam_member" "tf_apply_from_infra_env" {
  service_account_id = google_service_account.tf_apply.name
  role               = "roles/iam.workloadIdentityUser"
  member             = local.subject_infra
}

# Local build against the real sheet: the owner impersonates the reader, no key file.
resource "google_service_account_iam_member" "reader_owner_token_creator" {
  service_account_id = google_service_account.reader.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.owner_member
}

# Detailed plans are reviewed locally with the CI's read-only identity (ADR-17):
# GOOGLE_IMPERSONATE_SERVICE_ACCOUNT=<tf-plan email> terraform plan
resource "google_service_account_iam_member" "tf_plan_owner_token_creator" {
  service_account_id = google_service_account.tf_plan.name
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = var.owner_member
}
