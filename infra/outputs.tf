# Values for the GitHub secrets (see docs/infra-bootstrap.md). All sensitive: CI never prints them.
# Read locally with: terraform output -raw <name>

output "wif_provider" {
  description = "Value for the GCP_WIF_PROVIDER secret."
  value       = google_iam_workload_identity_pool_provider.github.name
  sensitive   = true
}

output "reader_sa_email" {
  description = "Value for the READER_SA_EMAIL secret."
  value       = google_service_account.reader.email
  sensitive   = true
}

output "tf_plan_sa_email" {
  description = "Value for the TF_PLAN_SA_EMAIL secret."
  value       = google_service_account.tf_plan.email
  sensitive   = true
}

output "tf_apply_sa_email" {
  description = "Value for the TF_APPLY_SA_EMAIL secret."
  value       = google_service_account.tf_apply.email
  sensitive   = true
}

output "state_bucket" {
  description = "Value for the TF_STATE_BUCKET secret."
  value       = google_storage_bucket.tfstate.name
  sensitive   = true
}
