
# This file was added to address the critical issue of missing Workload Identity bindings.

# Workload Identity binding for Command API
resource "google_service_account_iam_member" "command_api_workload_identity" {
  service_account_id = google_service_account.command_api.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/api-command]"
}

# Workload Identity binding for Read API
resource "google_service_account_iam_member" "read_api_workload_identity" {
  service_account_id = google_service_account.read_api.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/api-read]"
}

# Workload Identity binding for Embedder
resource "google_service_account_iam_member" "embedder_workload_identity" {
  service_account_id = google_service_account.embedder.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/embedder]"
}

# Workload Identity binding for RAG
resource "google_service_account_iam_member" "rag_workload_identity" {
  service_account_id = google_service_account.rag.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/rag]"
}

# Workload Identity binding for Saga Worker
resource "google_service_account_iam_member" "saga_worker_workload_identity" {
  service_account_id = google_service_account.saga_worker.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/saga-worker]"
}

# Missing IAM Roles from Audit

resource "google_project_iam_member" "api_read_bigquery_viewer" {
  project = var.project_id
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.read_api.email}"
}

resource "google_project_iam_member" "api_read_bigquery_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.read_api.email}"
}

resource "google_project_iam_member" "embedder_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.embedder.email}"
}

resource "google_project_iam_member" "rag_vertex_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.rag.email}"
}
