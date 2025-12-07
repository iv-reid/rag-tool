/**
 * Terraform Outputs for GCP Deployment
 */

# ============================================================================
# Pub/Sub Outputs
# ============================================================================

output "pubsub_topic_domain_events" {
  description = "Pub/Sub topic for domain events"
  value       = google_pubsub_topic.domain_events.name
}

output "pubsub_subscription_embedder" {
  description = "Pub/Sub subscription for embedder service"
  value       = google_pubsub_subscription.embedder.name
}

output "pubsub_subscription_saga" {
  description = "Pub/Sub subscription for saga worker"
  value       = google_pubsub_subscription.saga_worker.name
}

# ============================================================================
# BigQuery Outputs
# ============================================================================

output "bigquery_dataset_id" {
  description = "BigQuery dataset ID"
  value       = google_bigquery_dataset.agency_os.dataset_id
}

output "bigquery_dataset_location" {
  description = "BigQuery dataset location"
  value       = google_bigquery_dataset.agency_os.location
}

output "bigquery_table_events" {
  description = "BigQuery events table"
  value       = "${google_bigquery_dataset.agency_os.dataset_id}.${google_bigquery_table.domain_events.table_id}"
}

# ============================================================================
# Vertex AI Outputs
# ============================================================================

output "vertex_index_id" {
  description = "Vertex AI Vector Search index ID"
  value       = google_vertex_ai_index.document_embeddings.name
}

output "vertex_index_endpoint_id" {
  description = "Vertex AI Vector Search index endpoint ID"
  value       = google_vertex_ai_index_endpoint.document_embeddings.name
}

output "vertex_deployed_index_id" {
  description = "Vertex AI deployed index ID"
  value       = google_vertex_ai_index_endpoint_deployed_index.document_embeddings.deployed_index_id
}

output "vertex_index_full_name" {
  description = "Full resource name for Vertex AI Index (use this for VERTEX_INDEX_ID)"
  value       = google_vertex_ai_index.document_embeddings.name
}

output "vertex_index_endpoint_full_name" {
  description = "Full resource name for Index Endpoint (use this for VERTEX_INDEX_ENDPOINT_ID)"
  value       = google_vertex_ai_index_endpoint.document_embeddings.name
}

# ============================================================================
# Cloud Storage Outputs
# ============================================================================

output "storage_bucket_vectors" {
  description = "Cloud Storage bucket for vector index data"
  value       = google_storage_bucket.vector_index.name
}

output "storage_bucket_artifacts" {
  description = "Cloud Storage bucket for document artifacts"
  value       = google_storage_bucket.artifacts.name
}

# ============================================================================
# Service Account Outputs
# ============================================================================

output "service_account_command_api" {
  description = "Service account email for Command API"
  value       = google_service_account.command_api.email
}

output "service_account_read_api" {
  description = "Service account email for Read API"
  value       = google_service_account.read_api.email
}

output "service_account_embedder" {
  description = "Service account email for Embedder"
  value       = google_service_account.embedder.email
}

output "service_account_rag" {
  description = "Service account email for RAG service"
  value       = google_service_account.rag.email
}

output "service_account_saga_worker" {
  description = "Service account email for Saga worker"
  value       = google_service_account.saga_worker.email
}

# ============================================================================
# Configuration Output (for .env file)
# ============================================================================

output "env_config" {
  description = "Environment variables configuration"
  sensitive   = false
  value = {
    DEPLOYMENT_MODE           = "gcp"
    GCP_PROJECT_ID            = var.project_id
    GCP_LOCATION              = var.region
    PUBSUB_TOPIC              = google_pubsub_topic.domain_events.name
    BQ_DATASET                = google_bigquery_dataset.agency_os.dataset_id
    BQ_LOCATION               = google_bigquery_dataset.agency_os.location
    VERTEX_INDEX_ID           = google_vertex_ai_index.document_embeddings.name
    VERTEX_INDEX_ENDPOINT_ID  = google_vertex_ai_index_endpoint.document_embeddings.name
    STORAGE_BUCKET_ARTIFACTS  = google_storage_bucket.artifacts.name
  }
}
