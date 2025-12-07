/**
 * Terraform Variables for GCP Deployment
 */

variable "project_id" {
  description = "GCP Project ID"
  type        = string

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{4,28}[a-z0-9]$", var.project_id))
    error_message = "Project ID must be a valid GCP project ID."
  }
}

variable "billing_account" {
  description = "GCP Billing Account ID"
  type        = string
}

variable "region" {
  description = "GCP region for resources"
  type        = string
  default     = "us-central1"
}

variable "bigquery_dataset_id" {
  description = "BigQuery dataset ID for agency OS data"
  type        = string
  default     = "agency_os"

  validation {
    condition     = can(regex("^[a-zA-Z0-9_]+$", var.bigquery_dataset_id))
    error_message = "BigQuery dataset ID must contain only letters, numbers, and underscores."
  }
}

variable "bigquery_location" {
  description = "BigQuery dataset location"
  type        = string
  default     = "US"
}

variable "bigquery_cmek_kms_key" {
  description = "The KMS key to use for BigQuery CMEK"
  type        = string
  default     = ""
}

variable "environment" {
  description = "Environment name (dev, staging, production)"
  type        = string
  default     = "production"

  validation {
    condition     = contains(["dev", "staging", "production"], var.environment)
    error_message = "Environment must be dev, staging, or production"
  }
}

variable "enable_apis" {
  description = "Whether to enable required GCP APIs"
  type        = bool
  default     = true
}

variable "vector_index_dimensions" {
  description = "Vector embedding dimensions"
  type        = number
  default     = 384  # all-MiniLM-L6-v2

  validation {
    condition     = var.vector_index_dimensions > 0 && var.vector_index_dimensions <= 2048
    error_message = "Vector dimensions must be between 1 and 2048"
  }
}

variable "labels" {
  description = "Common labels to apply to all resources"
  type        = map(string)
  default = {
    project     = "stream-lakehouse-rag"
    managed-by  = "terraform"
    environment = "production"
  }
}
