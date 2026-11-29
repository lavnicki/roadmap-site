# Identifiers come from a git-ignored terraform.tfvars (local) or TF_VAR_* secrets (CI).
# Never commit real values: the repository is public (ADR-17).

variable "project_id" {
  description = "ID of the existing Google Cloud project (not managed here)."
  type        = string
}

variable "region" {
  description = "Region of the state bucket. us-central1 is inside the Cloud Storage free tier."
  type        = string
  default     = "us-central1"
}

variable "state_bucket_name" {
  description = "Globally unique name of the bucket that holds the Terraform state."
  type        = string
}

variable "reader_sa_account_id" {
  description = "account_id (the part before @) of the existing read-only service account."
  type        = string
}

variable "reader_sa_display_name" {
  description = "Display name of the existing read-only service account, kept as is so the import shows no diff."
  type        = string
}

variable "github_repository" {
  description = "owner/name of the repository trusted by the identity federation."
  type        = string
  default     = "lavnicki/roadmap-site"
}

variable "github_repository_id" {
  description = "Numeric id of the repository (gh api repos/OWNER/REPO --jq .id)."
  type        = string
}

variable "github_owner_id" {
  description = "Numeric id of the repository owner (gh api repos/OWNER/REPO --jq .owner.id)."
  type        = string
}

variable "owner_member" {
  description = "IAM member of the owner (user:<google account>). Gets TokenCreator on the reader SA for local builds."
  type        = string
}
