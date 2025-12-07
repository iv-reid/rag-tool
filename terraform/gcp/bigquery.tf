
# This file was added to address the critical issue of BigQuery materialized views not being created.
# It defines a resource to execute the bigquery_views.sql script.

resource "google_bigquery_job" "create_views" {
  job_id = "create-materialized-views-${formatdate("YYYYMMDDhhmmss", timestamp())}"

  query {
    query = templatefile("${path.module}/bigquery_views.sql", {
      PROJECT_ID = var.project_id
    })
    create_disposition = "CREATE_IF_NEEDED"
    write_disposition  = "WRITE_TRUNCATE"
    use_legacy_sql     = false
  }

  depends_on = [
    google_bigquery_dataset.agency_os,
    google_bigquery_table.domain_events,
  ]
}
