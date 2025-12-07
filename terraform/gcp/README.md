# Terraform for GCP Deployment

This directory contains Terraform configurations to provision all GCP infrastructure needed for Stream Lakehouse RAG (Option 2).

## What Gets Provisioned

### Event Streaming (Pub/Sub)
- `domain-events` topic for event sourcing
- `domain-events-dlq` dead letter queue topic
- Subscriptions for Embedder and Saga Worker services

### Data Warehouse (BigQuery)
- `agency_os` dataset
- `domain_events` table (partitioned by day, clustered by aggregate)
- Streaming ingestion configuration

### Vector Search (Vertex AI)
- Vector index for document embeddings (384 dimensions)
- Index endpoint for querying
- Deployed index with auto-scaling (1-3 replicas)

### Storage (Cloud Storage)
- Bucket for vector index deltas
- Bucket for document artifacts

### IAM (Service Accounts & Permissions)
- Service accounts for each service (Command API, Read API, Embedder, RAG, Saga Worker)
- Least-privilege IAM roles for each service

## Prerequisites

1. **GCP Project:**
   ```bash
   gcloud projects create your-project-id
   gcloud config set project your-project-id
   ```

2. **Enable Billing:**
   ```bash
   gcloud beta billing accounts list
   gcloud beta billing projects link your-project-id \
     --billing-account=YOUR-BILLING-ACCOUNT-ID
   ```

3. **Install Terraform:**
   ```bash
   # macOS
   brew install terraform

   # Or download from: https://www.terraform.io/downloads
   ```

4. **Authenticate with GCP:**
   ```bash
   gcloud auth application-default login
   ```

## Usage

### 1. Initialize Terraform

```bash
cd terraform/gcp
terraform init
```

### 2. Configure Variables

Copy the example variables file and edit:

```bash
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
project_id = "your-actual-project-id"
region     = "us-central1"
environment = "production"
```

### 3. Review the Plan

```bash
terraform plan
```

This will show you what will be created without actually creating it.

### 4. Apply the Configuration

```bash
terraform apply
```

Type `yes` when prompted to confirm.

**Time:** Provisioning takes ~10-15 minutes (Vertex AI index deployment is slow).

### 5. Get Outputs

After apply completes, get the configuration values:

```bash
terraform output

# Or get specific output
terraform output -json env_config
```

## Outputs

Key outputs you'll need for your `.env` file:

```bash
# Get all env vars in one command
terraform output -json env_config | jq -r 'to_entries | .[] | "\(.key)=\(.value)"'
```

This will output something like:

```bash
DEPLOYMENT_MODE=gcp
GCP_PROJECT_ID=your-project-id
GCP_LOCATION=us-central1
PUBSUB_TOPIC=domain-events
BQ_DATASET=agency_os
BQ_LOCATION=US
VERTEX_INDEX_ID=projects/.../indexes/...
VERTEX_INDEX_ENDPOINT_ID=projects/.../indexEndpoints/...
STORAGE_BUCKET_ARTIFACTS=your-project-id-artifacts
```

## Cost Estimation

Estimated monthly costs with moderate usage:

| Resource | Cost/Month |
|----------|------------|
| Pub/Sub (10M messages) | $4 |
| BigQuery (100 GB storage, 1 TB queries) | $35 |
| Vertex AI Vector Search (100K queries, 1M vectors) | $25 |
| Cloud Storage (50 GB) | $1 |
| **Total** | **~$65/month** |

**Cost varies by usage.** Use the [GCP Pricing Calculator](https://cloud.google.com/products/calculator) for detailed estimates.

## Updating Infrastructure

To modify the infrastructure:

1. Edit the `.tf` files
2. Run `terraform plan` to review changes
3. Run `terraform apply` to apply changes

Example: Increase vector index replicas:

```hcl
# In main.tf, update automatic_resources
automatic_resources {
  min_replica_count = 2  # Was 1
  max_replica_count = 5  # Was 3
}
```

Then apply:

```bash
terraform apply
```

## Destroying Infrastructure

⚠️ **WARNING:** This will delete all resources and data!

```bash
terraform destroy
```

To destroy specific resources:

```bash
# Destroy only the vector index
terraform destroy -target=google_vertex_ai_index.document_embeddings
```

## Troubleshooting

### API Not Enabled

If you get "API not enabled" errors:

```bash
gcloud services enable pubsub.googleapis.com
gcloud services enable bigquery.googleapis.com
gcloud services enable aiplatform.googleapis.com
gcloud services enable run.googleapis.com
gcloud services enable storage-api.googleapis.com
```

### Insufficient Permissions

Ensure your GCP user has these roles:

```bash
gcloud projects add-iam-policy-binding your-project-id \
  --member="user:your-email@example.com" \
  --role="roles/owner"
```

Or minimum required roles:
- `roles/editor`
- `roles/iam.serviceAccountAdmin`
- `roles/resourcemanager.projectIamAdmin`

### Vertex AI Quota

If index deployment fails with quota errors:

```bash
gcloud alpha compute project-info describe --project=your-project-id
```

Request quota increase at: https://console.cloud.google.com/iam-admin/quotas

### State Lock Issues

If terraform gets stuck with a lock:

```bash
terraform force-unlock <LOCK_ID>
```

## Remote State (Optional)

To use GCS backend for state storage:

1. Create state bucket:

```bash
gsutil mb -p your-project-id gs://your-project-id-terraform-state
gsutil versioning set on gs://your-project-id-terraform-state
```

2. Uncomment backend config in `main.tf`:

```hcl
backend "gcs" {
  bucket = "your-project-id-terraform-state"
  prefix = "stream-lakehouse-rag"
}
```

3. Re-initialize:

```bash
terraform init -migrate-state
```

## Next Steps

After Terraform provisioning:

1. **Create BigQuery views:** Run `terraform/gcp/bigquery_views.sql`
2. **Configure services:** Update service environment variables with Terraform outputs
3. **Deploy services:** Use Cloud Run deployment scripts
4. **Test connectivity:** Run health checks

See: `../../DEPLOYMENT_GCP_GUIDE.md` for full deployment instructions.

## Additional Resources

- [GCP Terraform Provider Docs](https://registry.terraform.io/providers/hashicorp/google/latest/docs)
- [Vertex AI Vector Search](https://cloud.google.com/vertex-ai/docs/vector-search/overview)
- [BigQuery Streaming](https://cloud.google.com/bigquery/docs/streaming-data-into-bigquery)
- [Pub/Sub Best Practices](https://cloud.google.com/pubsub/docs/publisher)
