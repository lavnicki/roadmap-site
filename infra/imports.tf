# Resources that existed before this root (R1): adopted, not recreated.
# The reader keeps its email, so the sheet stays shared with it.

import {
  to = google_service_account.reader
  id = "projects/${var.project_id}/serviceAccounts/${var.reader_sa_account_id}@${var.project_id}.iam.gserviceaccount.com"
}

import {
  to = google_project_service.this["sheets.googleapis.com"]
  id = "${var.project_id}/sheets.googleapis.com"
}
