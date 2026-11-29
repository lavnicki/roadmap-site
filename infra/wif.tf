# GitHub Actions OIDC -> Google Cloud, without keys (ADR-15).

resource "google_iam_workload_identity_pool" "github" {
  project                   = var.project_id
  workload_identity_pool_id = "github"
  display_name              = "GitHub Actions"
  description               = "OIDC tokens from GitHub Actions"

  depends_on = [google_project_service.this]
}

resource "google_iam_workload_identity_pool_provider" "github" {
  project                            = var.project_id
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "roadmap-site"
  display_name                       = "roadmap-site repository"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }

  attribute_mapping = {
    "google.subject"                = "assertion.sub"
    "attribute.repository"          = "assertion.repository"
    "attribute.repository_id"       = "assertion.repository_id"
    "attribute.repository_owner_id" = "assertion.repository_owner_id"
    "attribute.ref"                 = "assertion.ref"
  }

  # Numeric ids: a repository recreated with the same name does not match.
  attribute_condition = "assertion.repository_id == \"${var.github_repository_id}\" && assertion.repository_owner_id == \"${var.github_owner_id}\""
}

locals {
  # projects/<number>/locations/global/workloadIdentityPools/github
  pool = google_iam_workload_identity_pool.github.name

  # Jobs on main without an environment (publish build job, audit).
  subject_main = "principal://iam.googleapis.com/${local.pool}/subject/repo:${var.github_repository}:ref:refs/heads/main"
  # Only jobs that run in the infra environment (approval required).
  subject_infra = "principal://iam.googleapis.com/${local.pool}/subject/repo:${var.github_repository}:environment:infra"
  # Any job of this repository (same-repo pull requests).
  any_job = "principalSet://iam.googleapis.com/${local.pool}/attribute.repository/${var.github_repository}"
}
