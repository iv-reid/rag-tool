/**
 * GCP Infrastructure for Stream Lakehouse RAG (Option 2)
 *
 * Provisions:
 * - Pub/Sub topics and subscriptions (replaces Kafka)
 * - BigQuery dataset and tables (replaces Materialize)
 * - Vertex AI Vector Search index (replaces Qdrant)
 * - Cloud Storage buckets
 * - IAM service accounts and permissions
 */

terraform {
  required_version = ">= 1.5.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }

  # Uncomment to use GCS backend for state
  # backend "gcs" {
  #   bucket = "your-terraform-state-bucket"
  #   prefix = "stream-lakehouse-rag"
  # }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# Enable required APIs
resource "google_project_service" "pubsub" {
  service            = "pubsub.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "bigquery" {
  service            = "bigquery.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "aiplatform" {
  service            = "aiplatform.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "run" {
  service            = "run.googleapis.com"
  disable_on_destroy = false
}

resource "google_project_service" "storage" {
  service            = "storage-api.googleapis.com"
  disable_on_destroy = false
}

# ============================================================================
# Pub/Sub (Event Streaming)
# ============================================================================

# Main topic for domain events
resource "google_pubsub_topic" "domain_events" {
  name = "domain-events"

  # Enable message ordering (important for event sourcing)
  enable_message_ordering = true
  message_retention_duration = "86400s" # 1 day

  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }

  depends_on = [google_project_service.pubsub]
}

# Dead letter topic for failed messages
resource "google_pubsub_topic" "domain_events_dlq" {
  name = "domain-events-dlq"

  depends_on = [google_project_service.pubsub]
}

# Subscription for Embedder service
resource "google_pubsub_subscription" "embedder" {
  name  = "embedder-subscription"
  topic = google_pubsub_topic.domain_events.name

  # Message retention: 7 days
  message_retention_duration = "604800s"

  # Ack deadline: 60 seconds
  ack_deadline_seconds = 60

  # Retry policy
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }

  # Dead letter policy
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.domain_events_dlq.id
    max_delivery_attempts = 5
  }

  # Filter for deliverable events
  filter = "attributes.event_type = \"deliverable.approved\" OR attributes.event_type = \"proposal.signed\""

  depends_on = [google_project_service.pubsub]
}

# Subscription for Saga worker
resource "google_pubsub_subscription" "saga_worker" {
  name  = "saga-worker-subscription"
  topic = google_pubsub_topic.domain_events.name

  message_retention_duration = "604800s"
  ack_deadline_seconds       = 120  # Sagas may take longer

  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }

  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.domain_events_dlq.id
    max_delivery_attempts = 3
  }

  # Filter for saga-relevant events
  filter = "attributes.event_type = \"contract.signed\" OR attributes.event_type = \"deliverable.submitted\""

  depends_on = [google_project_service.pubsub]
}

# ============================================================================
# BigQuery (CQRS Read Side)
# ============================================================================

# Dataset for agency OS data
resource "google_bigquery_dataset" "agency_os" {
  dataset_id    = var.bigquery_dataset_id
  friendly_name = "Agency OS Data"
  description   = "CQRS read models for Stream Lakehouse RAG"
  location      = var.bigquery_location

  encryption_configuration {
    kms_key_name = var.bigquery_cmek_kms_key
  }

  # Data retention: 90 days for deleted tables
  default_table_expiration_ms = 7776000000  # 90 days

  depends_on = [google_project_service.bigquery]
}

# Domain events table (event store)
resource "google_bigquery_table" "domain_events" {
  dataset_id = google_bigquery_dataset.agency_os.dataset_id
  table_id   = "domain_events"

  # Partitioned by occurred_at for performance
  time_partitioning {
    type  = "DAY"
    field = "occurred_at"
  }

  # Clustered by aggregate_id for faster lookups
  clustering = ["aggregate_type", "aggregate_id", "account_id"]

  schema = file("${path.module}/schemas/domain_events.json")

  depends_on = [google_bigquery_dataset.agency_os]
}

# Pub/Sub to BigQuery streaming
resource "google_bigquery_table" "pubsub_to_bq_subscription" {
  dataset_id = google_bigquery_dataset.agency_os.dataset_id
  table_id   = "events_streaming"

  # Streaming buffer from Pub/Sub
  external_data_configuration {
    autodetect    = false
    source_format = "GOOGLE_SHEETS"  # Placeholder - actual streaming done via Dataflow
  }
}

# ============================================================================
# Cloud Storage
# ============================================================================

# Bucket for vector index data
resource "google_storage_bucket" "vector_index" {
  name          = "${var.project_id}-vector-index"
  location      = var.region
  force_destroy = false

  uniform_bucket_level_access = true

  versioning {
    enabled = true
  }

  lifecycle_rule {
    condition {
      age = 30
    }
    action {
      type = "Delete"
    }
  }

  depends_on = [google_project_service.storage]
}

# Bucket for document artifacts
resource "google_storage_bucket" "artifacts" {
  name          = "${var.project_id}-artifacts"
  location      = var.region
  force_destroy = false

  uniform_bucket_level_access = true

  versioning {
    enabled = true
  }

  depends_on = [google_project_service.storage]
}

# ============================================================================
# Vertex AI Vector Search
# ============================================================================

# Vector index for document embeddings
resource "google_vertex_ai_index" "document_embeddings" {
  display_name = "document-embeddings"
  description  = "Vector index for RAG document embeddings"
  region       = var.region

  metadata {
    contents_delta_uri = "gs://${google_storage_bucket.vector_index.name}/deltas"

    config {
      dimensions                  = 384  # all-MiniLM-L6-v2
      approximate_neighbors_count = 150
      shard_size                  = "SHARD_SIZE_SMALL"
      distance_measure_type       = "DOT_PRODUCT_DISTANCE"

      algorithm_config {
        tree_ah_config {
          leaf_node_embedding_count    = 1000
          leaf_nodes_to_search_percent = 10
        }
      }
    }
  }

  depends_on = [
    google_project_service.aiplatform,
    google_storage_bucket.vector_index,
  ]
}

# Index endpoint for querying
resource "google_vertex_ai_index_endpoint" "document_embeddings" {
  display_name = "document-embeddings-endpoint"
  description  = "Endpoint for querying document embeddings"
  region       = var.region

  depends_on = [google_project_service.aiplatform]
}

# Deploy index to endpoint
resource "google_vertex_ai_index_endpoint_deployed_index" "default" {
  index_endpoint = google_vertex_ai_index_endpoint.document_embeddings.id
  index          = google_vertex_ai_index.document_embeddings.id
  deployed_index_id = "document_embeddings_v1"

  display_name = "Document Embeddings v1"

  dedicated_resources {
    machine_spec {
      machine_type = "n1-standard-2"  # Minimum for private endpoint
    }
    min_replica_count = 1
    max_replica_count = 2
  }

  # ⚠️ This takes 30-60 minutes to deploy!
  timeouts {
    create = "2h"
    update = "2h"
  }

  depends_on = [google_vertex_ai_index.document_embeddings]
}

# ============================================================================
# IAM Service Accounts
# ============================================================================

# Service account for Command API
resource "google_service_account" "command_api" {
  account_id   = "command-api-sa"
  display_name = "Command API Service Account"
  description  = "Service account for Command API (write operations)"
}

# Service account for Read API
resource "google_service_account" "read_api" {
  account_id   = "read-api-sa"
  display_name = "Read API Service Account"
  description  = "Service account for Read API (query operations)"
}

# Service account for Embedder
resource "google_service_account" "embedder" {
  account_id   = "embedder-sa"
  display_name = "Embedder Service Account"
  description  = "Service account for Embedder service"
}

# Service account for RAG
resource "google_service_account" "rag" {
  account_id   = "rag-sa"
  display_name = "RAG Service Account"
  description  = "Service account for RAG service"
}

# Service account for Saga Worker
resource "google_service_account" "saga_worker" {
  account_id   = "saga-worker-sa"
  display_name = "Saga Worker Service Account"
  description  = "Service account for Saga worker"
}

# ============================================================================
# IAM Permissions
# ============================================================================

# Command API: Pub/Sub publisher
resource "google_pubsub_topic_iam_member" "command_api_publisher" {
  topic  = google_pubsub_topic.domain_events.name
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.command_api.email}"
}

# Read API: BigQuery data viewer
resource "google_bigquery_dataset_iam_member" "read_api_viewer" {
  dataset_id = google_bigquery_dataset.agency_os.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.read_api.email}"
}

resource "google_project_iam_member" "read_api_job_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.read_api.email}"
}

# Embedder: Pub/Sub subscriber + Vector Search writer
resource "google_pubsub_subscription_iam_member" "embedder_subscriber" {
  subscription = google_pubsub_subscription.embedder.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.embedder.email}"
}

resource "google_project_iam_member" "embedder_ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.embedder.email}"
}

resource "google_storage_bucket_iam_member" "embedder_storage" {
  bucket = google_storage_bucket.artifacts.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.embedder.email}"
}

# RAG: Vector Search reader + Vertex AI user
resource "google_project_iam_member" "rag_ai_user" {
  project = var.project_id
  role    = "roles/aiplatform.user"
  member  = "serviceAccount:${google_service_account.rag.email}"
}

# Saga Worker: Pub/Sub subscriber + BigQuery reader + Pub/Sub publisher
resource "google_pubsub_subscription_iam_member" "saga_subscriber" {
  subscription = google_pubsub_subscription.saga_worker.name
  role         = "roles/pubsub.subscriber"
  member       = "serviceAccount:${google_service_account.saga_worker.email}"
}

resource "google_pubsub_topic_iam_member" "saga_publisher" {
  topic  = google_pubsub_topic.domain_events.name
  role   = "roles/pubsub.publisher"
  member = "serviceAccount:${google_service_account.saga_worker.email}"
}

resource "google_bigquery_dataset_iam_member" "saga_viewer" {
  dataset_id = google_bigquery_dataset.agency_os.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.saga_worker.email}"
}
