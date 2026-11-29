# Remote state lives in a GCS bucket that this root creates itself (ADR-13).
# The bucket name is passed at init time: terraform init -backend-config="bucket=<name>".
terraform {
  required_version = ">= 1.9"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  backend "gcs" {}
}

provider "google" {
  project = var.project_id
  region  = var.region
}
