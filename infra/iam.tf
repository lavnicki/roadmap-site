# Least privilege per CI identity (ADR-16). Additive *_iam_member only: authoritative
# *_iam_policy / *_iam_binding resources would remove grants made by hand.

locals {
  tf_plan_project_roles = toset([
    "roles/viewer",
    "roles/iam.securityReviewer",
  ])

  tf_apply_project_roles = toset([
    "roles/iam.serviceAccountAdmin",
    "roles/iam.workloadIdentityPoolAdmin",
    "roles/resourcemanager.projectIamAdmin",
    "roles/serviceusage.serviceUsageAdmin",
  ])
}

resource "google_project_iam_member" "tf_plan" {
  for_each = local.tf_plan_project_roles

  project = var.project_id
  role    = each.value
  member  = google_service_account.tf_plan.member
}

resource "google_project_iam_member" "tf_apply" {
  for_each = local.tf_apply_project_roles

  project = var.project_id
  role    = each.value
  member  = google_service_account.tf_apply.member
}

# The state lock is an object write, so plan needs objectAdmin on the state bucket.
resource "google_storage_bucket_iam_member" "tf_plan_state" {
  bucket = google_storage_bucket.tfstate.name
  role   = "roles/storage.objectAdmin"
  member = google_service_account.tf_plan.member
}

resource "google_storage_bucket_iam_member" "tf_apply_state" {
  bucket = google_storage_bucket.tfstate.name
  role   = "roles/storage.admin"
  member = google_service_account.tf_apply.member
}
