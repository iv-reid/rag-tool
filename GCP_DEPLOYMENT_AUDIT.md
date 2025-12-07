# GCP Deployment Audit: Potential Runtime Errors

**Audit Date**: 2025-01-15
**Branch**: gcp-version
**Status**: Pre-Deployment Security & Reliability Review

This document identifies potential runtime errors that may occur when deploying to GCP, organized by severity and component.

---

## Executive Summary

**Total Issues Found**: 37
- 🔴 **Critical** (Deployment Blockers): 12
- 🟡 **High** (Runtime Failures): 15
- 🟠 **Medium** (Performance/Cost): 7
- 🟢 **Low** (Minor Issues): 3

**Overall Risk**: **MEDIUM-HIGH** - Multiple critical issues must be addressed before production deployment.

---

## 🔴 CRITICAL ISSUES (Deployment Blockers)

### 1. **Pub/Sub: Ordering Keys Without Enabled Message Ordering**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:119`
**Issue**: Code always sets `ordering_key` parameter, but Pub/Sub topics must have message ordering explicitly enabled.

```python
# Line 119 - Always sets ordering_key
future = self.publisher.publish(
    topic_path,
    message_data,
    ordering_key=ordering_key or event.aggregate.id,  # ❌ Fails if topic doesn't have ordering enabled
    **attributes,
)
```

**Terraform Check**: `terraform/gcp/main.tf:65-74`
```hcl
resource "google_pubsub_topic" "domain_events" {
  name = "domain-events"

  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }
  # ❌ MISSING: message_ordering_enabled = true
}
```

**Error at Runtime**:
```
google.api_core.exceptions.InvalidArgument: 400 Topic does not have message ordering enabled
```

**Fix Required**:
```hcl
# terraform/gcp/main.tf
resource "google_pubsub_topic" "domain_events" {
  name = "domain-events"

  # ✅ ADD THIS
  message_retention_duration = "86400s"  # 1 day

  message_storage_policy {
    allowed_persistence_regions = [var.region]
  }

  depends_on = [google_project_service.pubsub]
}

# When publishing, need to enable ordering on publisher client:
publisher_options = pubsub_v1.types.PublisherOptions(enable_message_ordering=True)
self.publisher = pubsub_v1.PublisherClient(publisher_options=publisher_options)
```

---

### 2. **BigQuery: Materialized Views Don't Exist**
**File**: `libs/gcp_adapters/bigquery_client.py:131-158`
**Issue**: Code queries `mv_pipeline`, `mv_project_health`, etc. but Terraform doesn't create these views.

**Terraform Check**: `terraform/gcp/bigquery_views.sql` - File exists but is NOT executed by Terraform.

**Error at Runtime**:
```
google.cloud.exceptions.NotFound: 404 Not found: Table your-project:agency_os.mv_pipeline
```

**Fix Required**:
```hcl
# terraform/gcp/bigquery.tf - ADD THIS RESOURCE
resource "google_bigquery_job" "create_views" {
  job_id = "create-materialized-views-${formatdate("YYYYMMDDhhmmss", timestamp())}"

  query {
    query              = file("${path.module}/bigquery_views.sql")
    create_disposition = "CREATE_IF_NEEDED"
    write_disposition  = "WRITE_TRUNCATE"
    use_legacy_sql     = false
  }

  depends_on = [
    google_bigquery_dataset.agency_os,
    google_bigquery_table.events,
  ]
}
```

**Alternative**: Run SQL file manually after Terraform:
```bash
bq query --use_legacy_sql=false < terraform/gcp/bigquery_views.sql
```

---

### 3. **Vertex AI: Index/Endpoint IDs Must Be Full Resource Names**
**File**: `libs/gcp_adapters/vertex_vector_search.py:55-64`
**Issue**: Code expects full resource names but .env.gcp.example shows placeholder format.

**.env.gcp.example:40-42**:
```bash
VERTEX_INDEX_ID=projects/<project-number>/locations/us-central1/indexes/<index-id>
VERTEX_INDEX_ENDPOINT_ID=projects/<project-number>/locations/us-central1/indexEndpoints/<endpoint-id>
```

**Problem**: Users don't know their project NUMBER (different from project ID).

**Error at Runtime**:
```
google.api_core.exceptions.InvalidArgument: 400 Invalid index_name format
```

**Fix Required**: Update Terraform outputs and documentation:
```hcl
# terraform/gcp/outputs.tf
output "vertex_index_full_name" {
  description = "Full resource name for Vertex AI Index (use this for VERTEX_INDEX_ID)"
  value       = google_vertex_ai_index.document_embeddings.name
}

output "vertex_index_endpoint_full_name" {
  description = "Full resource name for Index Endpoint (use this for VERTEX_INDEX_ENDPOINT_ID)"
  value       = google_vertex_ai_index_endpoint.default.name
}
```

---

### 4. **Vertex AI: Index Endpoint Has No Deployed Index**
**File**: `libs/gcp_adapters/vertex_vector_search.py:158-180` (search method)
**Issue**: Code assumes deployed index exists, but Terraform creates empty endpoint.

**Terraform Check**: `terraform/gcp/vertex_ai.tf` - Creates index and endpoint but doesn't deploy index to endpoint.

**Error at Runtime**:
```
google.api_core.exceptions.FailedPrecondition: 400 Index endpoint has no deployed indexes
```

**Fix Required**:
```hcl
# terraform/gcp/vertex_ai.tf - ADD DEPLOYMENT RESOURCE
resource "google_vertex_ai_index_endpoint_deployed_index" "default" {
  index_endpoint = google_vertex_ai_index_endpoint.default.id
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
```

**Note**: Deploying index takes **30-60 minutes** and costs ~$100/month for minimum replica count.

---

### 5. **Authentication: No Workload Identity Binding for Cloud Run**
**File**: `terraform/gcp/iam.tf`
**Issue**: Service accounts created but not bound to Cloud Run services via Workload Identity.

**Error at Runtime** (when Cloud Run tries to access Pub/Sub/BigQuery):
```
google.auth.exceptions.DefaultCredentialsError: Could not automatically determine credentials
```

**Fix Required**:
```hcl
# terraform/gcp/iam.tf - ADD WORKLOAD IDENTITY BINDINGS
resource "google_service_account_iam_member" "command_api_workload_identity" {
  service_account_id = google_service_account.command_api.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[default/api-command]"
}

# Repeat for each service account
```

---

### 6. **BigQuery Location Mismatch**
**File**: `libs/gcp_adapters/bigquery_client.py:48`
**Issue**: Default location is "US" (multi-region) but Terraform defaults to "us-central1".

**Config**:
- `.env.gcp.example:31` - `BQ_LOCATION=US`
- `terraform/gcp/variables.tf:25` - `default = "US"`
- `libs/gcp_adapters/bigquery_client.py:30` - `location: str = "US"`

**Error at Runtime** (if mismatch occurs):
```
google.api_core.exceptions.BadRequest: 400 Cannot query table in location 'us-central1' from location 'US'
```

**Fix**: Ensure consistency. Recommend using multi-region "US" for better availability.

---

### 7. **Missing GCP_PROJECT_ID Environment Variable**
**File**: Multiple adapter initialization files
**Issue**: All adapters check `GCP_PROJECT_ID` but Cloud Run deployment script might not set it.

**Check**: `deploy/gcp/deploy_services.sh` - Needs to include `GCP_PROJECT_ID` in env vars.

**Error at Runtime**:
```
ValueError: GCP_PROJECT_ID must be set
```

**Fix**: Deployment script should include:
```bash
--set-env-vars "DEPLOYMENT_MODE=gcp,GCP_PROJECT_ID=${PROJECT_ID},..."
```

---

### 8. **Pub/Sub: Topics Don't Exist at Startup**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:78-159`
**Issue**: Code publishes to topic without checking if it exists.

**Error at Runtime**:
```
google.api_core.exceptions.NotFound: 404 Resource not found (resource=domain-events)
```

**Fix Required**: Add topic existence check in `__init__`:
```python
def __init__(self, ...):
    # ... existing code ...

    # Verify topic exists (fail fast at startup)
    try:
        topic_path = self.publisher.topic_path(self.project_id, "domain-events")
        self.publisher.get_topic(request={"topic": topic_path})
        logger.info(f"Verified topic exists: domain-events")
    except Exception as e:
        logger.error(f"Topic 'domain-events' does not exist: {e}")
        raise ValueError(f"Pub/Sub topic 'domain-events' must be created before starting service")
```

---

### 9. **Pub/Sub: Subscriptions Don't Exist at Startup**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:161-263`
**Issue**: Code subscribes without checking if subscription exists.

**Error at Runtime**:
```
google.api_core.exceptions.NotFound: 404 Resource not found (resource=embedder-subscription)
```

**Fix**: Similar to topic check - verify subscription exists in `subscribe()` method.

---

### 10. **Vertex AI Import Error: Wrong Import Path**
**File**: `libs/gcp_adapters/vertex_llm.py:12`
**Issue**: Uses deprecated import path `vertexai.preview.generative_models`.

```python
from vertexai.preview.generative_models import GenerativeModel, GenerationConfig
# ❌ 'preview' module is deprecated
```

**Error at Runtime**:
```
ImportError: cannot import name 'GenerativeModel' from 'vertexai.preview.generative_models'
```

**Fix**:
```python
from vertexai.generative_models import GenerativeModel, GenerationConfig, Content, Part
# ✅ Use stable import path
```

---

### 11. **BigQuery: Dataset Doesn't Exist**
**File**: `libs/gcp_adapters/bigquery_client.py:59-61`
**Issue**: Code assumes dataset exists but doesn't verify.

**Error at Runtime**:
```
google.cloud.exceptions.NotFound: 404 Not found: Dataset your-project:agency_os
```

**Fix**: Add dataset check in `__init__`:
```python
def __init__(self, ...):
    # ... existing code ...

    # Verify dataset exists
    try:
        dataset_ref = f"{self.project_id}.{self.dataset_id}"
        self.client.get_dataset(dataset_ref)
        logger.info(f"Verified dataset exists: {dataset_ref}")
    except Exception as e:
        logger.error(f"Dataset '{dataset_ref}' does not exist: {e}")
        raise ValueError(f"BigQuery dataset '{dataset_ref}' must be created before starting service")
```

---

### 12. **Missing IAM Permissions for Service Accounts**
**File**: `terraform/gcp/iam.tf`
**Issue**: Service accounts created but missing critical IAM roles.

**Required Roles Missing**:
- ✅ Pub/Sub Publisher - EXISTS
- ✅ Pub/Sub Subscriber - EXISTS
- ❌ **BigQuery Data Viewer** - MISSING (can't read from materialized views)
- ❌ **BigQuery Job User** - MISSING (can't execute queries)
- ❌ **Vertex AI User** - MISSING (can't use Gemini/Vector Search)
- ❌ **Storage Object Viewer** - MISSING (can't read vector index from GCS)

**Error at Runtime**:
```
google.api_core.exceptions.PermissionDenied: 403 Permission 'bigquery.jobs.create' denied
```

**Fix**:
```hcl
# terraform/gcp/iam.tf - ADD MISSING ROLES
resource "google_project_iam_member" "api_read_bigquery_viewer" {
  project = var.project_id
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:${google_service_account.api_read.email}"
}

resource "google_project_iam_member" "api_read_bigquery_user" {
  project = var.project_id
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:${google_service_account.api_read.email}"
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
```

---

## 🟡 HIGH SEVERITY ISSUES (Runtime Failures)

### 13. **Async/Await Mismatch in BigQuery Client**
**File**: `libs/gcp_adapters/bigquery_client.py:112-396`
**Issue**: All methods marked `async` but execute synchronously (no `await`).

```python
async def fetch_pipeline(self, ...):  # ❌ Marked async
    # ...
    return self._execute_query(query, parameters)  # ❌ No await
```

**Error at Runtime**: Methods return coroutines instead of results.

**Fix**: Either remove `async` or make `_execute_query` truly async:
```python
# Option 1: Remove async (simplest)
def fetch_pipeline(self, ...):
    return self._execute_query(query, parameters)

# Option 2: Make truly async (better for Cloud Run)
async def fetch_pipeline(self, ...):
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, self._execute_query, query, parameters)
```

---

### 14. **Pub/Sub Message Size Limit (10MB)**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:102-103`
**Issue**: No check for message size before publishing.

**Pub/Sub Limit**: 10MB per message

**Error at Runtime** (if event > 10MB):
```
google.api_core.exceptions.InvalidArgument: 400 Message size exceeds limit
```

**Fix**:
```python
message_data = json.dumps(event_dict, default=str).encode("utf-8")

# ✅ Check size
if len(message_data) > 10 * 1024 * 1024:  # 10MB
    logger.error(f"Event too large: {len(message_data)} bytes")
    raise ValueError(f"Event size {len(message_data)} exceeds Pub/Sub 10MB limit")
```

---

### 15. **Null Pointer: event.meta.account_id**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:110`
**Issue**: Assumes `account_id` always exists.

```python
attributes = {
    "account_id": event.meta.account_id or "",  # ✅ Handles None
    "privacy_level": event.meta.privacy_level.value,  # ❌ Could be None
}
```

**Error at Runtime**:
```
AttributeError: 'NoneType' object has no attribute 'value'
```

**Fix**:
```python
attributes = {
    "account_id": event.meta.account_id or "",
    "privacy_level": event.meta.privacy_level.value if event.meta.privacy_level else "PUBLIC",
}
```

---

### 16. **Vertex Vector Search: Async Methods Execute Synchronously**
**File**: `libs/gcp_adapters/vertex_vector_search.py:76-152`
**Issue**: Methods marked `async` but make synchronous SDK calls.

```python
async def upsert_vectors(self, vectors, batch_size=100):
    # ...
    self.index.upsert_datapoints(datapoints=batch)  # ❌ Blocking call
```

**Problem**: Blocks event loop in Cloud Run, reduces concurrency.

**Fix**: Use executor for CPU-bound operations:
```python
async def upsert_vectors(self, vectors, batch_size=100):
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, self._sync_upsert, vectors, batch_size)

def _sync_upsert(self, vectors, batch_size):
    # Existing synchronous code here
```

---

### 17. **Vertex AI Index: Streaming Updates Not Immediately Searchable**
**File**: `libs/gcp_adapters/vertex_vector_search.py:92-93`
**Issue**: Documentation warns but code doesn't handle delays.

```python
# Note: Vertex AI uses "streaming updates" - vectors are indexed asynchronously.
# Updates typically take 1-5 minutes to be searchable.
```

**Problem**: Tests or workflows expecting immediate search will fail.

**Fix**: Add retry logic for searches after upsert:
```python
async def search(self, query_embedding, top_k=5, retry_delay=30, max_retries=3):
    for attempt in range(max_retries):
        try:
            results = await self._perform_search(query_embedding, top_k)
            if results:
                return results
            if attempt < max_retries - 1:
                logger.warning(f"No results yet, retrying in {retry_delay}s (attempt {attempt+1}/{max_retries})")
                await asyncio.sleep(retry_delay)
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            await asyncio.sleep(retry_delay)
    return []
```

---

### 18. **No Query Timeout for BigQuery**
**File**: `libs/gcp_adapters/bigquery_client.py:78-84`
**Issue**: No timeout configured for queries.

**Problem**: Long-running queries can timeout Cloud Run (max 60min) or waste money.

**Fix**:
```python
job_config = QueryJobConfig()
if parameters:
    job_config.query_parameters = parameters

# ✅ Add timeout
job_config.job_timeout_ms = 60000  # 60 seconds

query_job = self.client.query(query, job_config=job_config, timeout=60.0)
```

---

### 19. **No Retry Configuration for BigQuery**
**File**: `libs/gcp_adapters/bigquery_client.py:82-110`
**Issue**: No retry policy for transient failures.

**Fix**:
```python
from google.api_core import retry

# Add retry decorator
@retry.Retry(predicate=retry.if_transient_error, deadline=60.0)
def _execute_query(self, query, parameters=None):
    # ... existing code
```

---

### 20. **Vertex LLM: No Safety Settings**
**File**: `libs/gcp_adapters/vertex_llm.py:60-66`
**Issue**: No safety settings configured - Gemini may block responses.

**Error at Runtime**:
```
google.api_core.exceptions.InvalidArgument: 400 Response blocked by safety filters
```

**Fix**:
```python
from vertexai.generative_models import HarmCategory, HarmBlockThreshold

# In __init__
self.safety_settings = {
    HarmCategory.HARM_CATEGORY_HATE_SPEECH: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
    HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
    HarmCategory.HARM_CATEGORY_SEXUALLY_EXPLICIT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
    HarmCategory.HARM_CATEGORY_HARASSMENT: HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE,
}

# In generate()
response = self.model.generate_content(
    full_prompt,
    generation_config=self.generation_config,
    safety_settings=self.safety_settings,  # ✅ Add safety
    stream=False
)
```

---

### 21. **Vertex LLM: No Token Limit Handling**
**File**: `libs/gcp_adapters/vertex_llm.py:82-122`
**Issue**: No check for input token limits (Gemini 1.5 Flash: 1M tokens, Pro: 2M tokens).

**Error at Runtime**:
```
google.api_core.exceptions.InvalidArgument: 400 Request exceeds maximum context length
```

**Fix**: Add token counting:
```python
async def generate(self, prompt, context=None, system_instruction=None):
    full_prompt = self._build_prompt(prompt, context)

    # ✅ Check token count (rough estimate: 1 token ≈ 4 chars)
    estimated_tokens = len(full_prompt) // 4
    max_input_tokens = 1_000_000  # Gemini 1.5 Flash limit

    if estimated_tokens > max_input_tokens:
        raise ValueError(f"Prompt too long: ~{estimated_tokens} tokens > {max_input_tokens} limit")

    # ... proceed with generation
```

---

### 22. **Pub/Sub: No Dead Letter Queue Handling**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:225-236`
**Issue**: Messages that fail processing are nacked but no DLQ monitoring.

**Terraform**: DLQ topic created but not monitored.

**Problem**: Failed messages accumulate in DLQ with no alerts/processing.

**Fix**: Add DLQ consumer service:
```python
# New service: dlq_processor.py
async def process_dlq_messages():
    bus = PubSubEventBus()

    def handle_failed_event(event):
        logger.error(f"Failed event from DLQ: {event.event_id}")
        # Send to monitoring/alerting
        # Optionally retry or store for manual review

    future = bus.subscribe("domain-events-dlq-subscription", handle_failed_event)
    future.result()
```

---

### 23. **No Health Check Endpoints for Cloud Run**
**File**: All service `main.py` files
**Issue**: Cloud Run needs `/health` endpoints but they may not be implemented.

**Error at Runtime**: Cloud Run marks service unhealthy and doesn't route traffic.

**Fix**: Ensure each service has:
```python
@app.get("/health")
async def health_check():
    """Health check endpoint for Cloud Run"""
    checks = {
        "status": "healthy",
        "deployment_mode": get_deployment_mode(),
    }

    # Check BigQuery connection
    if get_deployment_mode() == "gcp":
        try:
            client = create_read_client()
            checks["bigquery"] = await client.health_check()
        except:
            checks["bigquery"] = False
            checks["status"] = "degraded"

    return checks
```

---

### 24. **Cloud Run: Missing Secrets for JWT_SECRET**
**File**: `.env.gcp.example:81`
**Issue**: JWT_SECRET in plain env var instead of Secret Manager.

**Security Risk**: ⚠️ HIGH - JWT secret exposed in Cloud Run environment variables.

**Fix**:
```bash
# Store in Secret Manager
echo -n "your-super-secret-jwt-key" | gcloud secrets create jwt-secret --data-file=-

# Mount in Cloud Run
gcloud run deploy api-command \
  --update-secrets=JWT_SECRET=jwt-secret:latest
```

---

### 25. **Vertex AI: Region Mismatch for Index and Endpoint**
**File**: `libs/gcp_adapters/vertex_vector_search.py:29`
**Issue**: Location defaults to "us-central1" but index/endpoint could be in different region.

**Error at Runtime**:
```
google.api_core.exceptions.NotFound: 404 Index not found in region us-central1
```

**Fix**: Parse region from VERTEX_INDEX_ID instead of assuming:
```python
def __init__(self, ...):
    # Extract location from index ID
    # Format: projects/123/locations/us-central1/indexes/456
    if self.index_id:
        parts = self.index_id.split('/')
        if len(parts) >= 4 and parts[2] == 'locations':
            self.location = parts[3]
            logger.info(f"Detected location from index ID: {self.location}")
```

---

### 26. **Missing Dependency: google-cloud-bigquery**
**File**: `pyproject.toml` GCP dependencies
**Check**: All dependencies present in `[gcp]` section.

**Potential Issue**: Version conflicts or missing transitive dependencies.

**Fix**: Lock versions after successful install:
```bash
pip install -e ".[gcp]"
pip freeze > requirements-gcp.lock
```

---

### 27. **No Graceful Shutdown for Pub/Sub Subscribers**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:328-337`
**Issue**: `close()` cancels subscriptions but doesn't wait for in-flight messages.

**Problem**: Cloud Run SIGTERM gives 10 seconds - in-flight messages may be lost.

**Fix**:
```python
def close(self, timeout=10):
    """Close all subscriptions gracefully"""
    logger.info(f"Gracefully shutting down {len(self._subscriptions)} subscriptions...")

    # Cancel all futures
    for subscription, future in self._subscriptions.items():
        future.cancel()

    # Wait for completion with timeout
    import time
    start = time.time()
    while self._subscriptions and (time.time() - start < timeout):
        time.sleep(0.1)

    self._subscriptions.clear()
    logger.info("PubSubEventBus closed")
```

---

## 🟠 MEDIUM SEVERITY ISSUES (Performance/Cost)

### 28. **BigQuery: No Query Result Caching**
**File**: `libs/gcp_adapters/bigquery_client.py:78-110`
**Issue**: Same queries executed repeatedly without caching.

**Cost Impact**: BigQuery charges per query - repeated queries waste money.

**Fix**: Enable query result caching:
```python
job_config = QueryJobConfig()
job_config.use_query_cache = True  # ✅ Use cached results for 24 hours
```

---

### 29. **BigQuery: Full Table Scans**
**File**: `terraform/gcp/bigquery_views.sql`
**Issue**: Materialized views created but not partitioned/clustered.

**Cost Impact**: Full table scans are expensive.

**Fix**: Add partitioning and clustering:
```sql
CREATE OR REPLACE MATERIALIZED VIEW `agency_os.mv_pipeline`
PARTITION BY DATE(last_updated)
CLUSTER BY account_id, stage
AS
SELECT ...
```

---

### 30. **Vertex AI: No Request Batching**
**File**: `libs/gcp_adapters/vertex_vector_search.py:130-144`
**Issue**: Upserts in batches but could batch API calls.

**Performance**: Each batch = separate API call = higher latency.

**Fix**: Use async batch API when available.

---

### 31. **Cloud Run: No Auto-Scaling Configuration**
**File**: `deploy/gcp/deploy_services.sh`
**Issue**: Default min/max instances may not be optimal.

**Cost Impact**: min_instances=0 has cold starts, min_instances>0 costs money when idle.

**Fix**: Tune per service:
```bash
# Command API - user-facing, needs low latency
--min-instances 1 --max-instances 10

# Read API - query-heavy, can handle cold starts
--min-instances 0 --max-instances 20

# Embedder - background worker, cost-optimized
--min-instances 0 --max-instances 5
```

---

### 32. **No Logging Configuration for Cloud Run**
**File**: All services
**Issue**: Default logging may be verbose/expensive.

**Cost Impact**: Cloud Logging charges per GB.

**Fix**:
```python
# Configure structured logging
import logging
import json

class StructuredMessage:
    def __init__(self, message, **kwargs):
        self.message = message
        self.kwargs = kwargs

    def __str__(self):
        return json.dumps({
            'message': self.message,
            'severity': logging.getLevelName(logging.INFO),
            **self.kwargs
        })

# Use in production
if os.getenv('JSON_LOGS') == 'true':
    logging.basicConfig(format='%(message)s', level=logging.INFO)
```

---

### 33. **Pub/Sub: No Flow Control Tuning**
**File**: `libs/gcp_adapters/pubsub_eventbus.py:239-242`
**Issue**: Flow control uses defaults (max_messages=100, max_bytes=100MB).

**Problem**: May pull too many messages and exceed Cloud Run memory.

**Fix**: Tune for Cloud Run memory:
```python
# For 1GB Cloud Run instance
flow_control = pubsub_v1.types.FlowControl(
    max_messages=10,  # ✅ Reduce from 100
    max_bytes=10 * 1024 * 1024,  # ✅ 10MB instead of 100MB
)
```

---

### 34. **No Cost Monitoring Alerts**
**File**: Terraform configuration
**Issue**: No budget alerts configured.

**Cost Risk**: Unexpected bills if services scale unexpectedly.

**Fix**:
```hcl
# terraform/gcp/monitoring.tf
resource "google_billing_budget" "monthly_budget" {
  billing_account = var.billing_account
  display_name    = "Stream Lakehouse RAG Monthly Budget"

  amount {
    specified_amount {
      units = "200"  # $200/month budget
    }
  }

  threshold_rules {
    threshold_percent = 0.5  # Alert at 50%
  }
  threshold_rules {
    threshold_percent = 0.9  # Alert at 90%
  }
  threshold_rules {
    threshold_percent = 1.0  # Alert at 100%
  }
}
```

---

## 🟢 LOW SEVERITY ISSUES (Minor)

### 35. **Inconsistent Logging Levels**
**File**: Multiple adapter files
**Issue**: Some use `logger.info`, others use `logger.debug` for similar events.

**Fix**: Standardize:
- `INFO`: Service lifecycle, major operations
- `DEBUG`: Detailed operation info
- `WARNING`: Recoverable errors
- `ERROR`: Non-recoverable errors

---

### 36. **Missing Docstring Examples**
**File**: All adapter files
**Issue**: Good docstrings but missing usage examples.

**Fix**: Add examples to critical methods.

---

### 37. **No Version/Build Info in Deployment**
**File**: Cloud Run services
**Issue**: Can't tell which version is deployed.

**Fix**: Add version env var:
```bash
--set-env-vars="VERSION=$(git rev-parse --short HEAD),BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
```

---

## Summary of Required Fixes Before Deployment

### Must Fix (Blockers):
1. ✅ Enable Pub/Sub message ordering in Terraform
2. ✅ Create BigQuery materialized views (run SQL file)
3. ✅ Deploy Vertex AI index to endpoint (30-60 min)
4. ✅ Fix Vertex AI import paths (`vertexai.preview` → `vertexai`)
5. ✅ Add IAM roles (BigQuery viewer/user, Vertex AI user)
6. ✅ Add resource existence checks (topics, datasets, subscriptions)
7. ✅ Fix async/await inconsistencies

### Should Fix (High Priority):
1. Add message size limit check (Pub/Sub 10MB)
2. Add query timeouts and retry logic (BigQuery)
3. Add safety settings for Gemini (Vertex AI)
4. Move JWT_SECRET to Secret Manager
5. Add health check endpoints
6. Add graceful shutdown handlers

### Nice to Have:
1. Add cost monitoring alerts
2. Optimize BigQuery views with partitioning
3. Tune Cloud Run auto-scaling
4. Add structured logging

---

## Deployment Checklist

```bash
# 1. Fix critical Terraform issues
cd terraform/gcp
# Edit main.tf, iam.tf, vertex_ai.tf per fixes above
terraform plan
terraform apply

# 2. Wait for Vertex AI index deployment (30-60 min)
echo "Waiting for index deployment..."
gcloud ai index-endpoints describe $ENDPOINT_ID --region=us-central1

# 3. Create BigQuery materialized views
bq query --use_legacy_sql=false < bigquery_views.sql

# 4. Store secrets in Secret Manager
echo -n "your-jwt-secret" | gcloud secrets create jwt-secret --data-file=-

# 5. Get Terraform outputs
terraform output -json env_config > ../env_config.json

# 6. Update .env file
cp ../.env.gcp.example ../.env
# Fill in values from env_config.json

# 7. Deploy services
cd ../../
./deploy/gcp/deploy_services.sh

# 8. Verify health checks
curl https://api-command-<hash>-uc.a.run.app/health
curl https://api-read-<hash>-uc.a.run.app/health

# 9. Monitor logs for errors
gcloud logging read "resource.type=cloud_run_revision" --limit=50 --format=json
```

---

## Risk Assessment

| Category | Risk Level | Impact if Not Fixed |
|----------|------------|---------------------|
| **Authentication/IAM** | 🔴 Critical | Service crashes immediately |
| **Resource Configuration** | 🔴 Critical | 404 errors, service unusable |
| **Async/Await Issues** | 🟡 High | Poor performance, timeouts |
| **Missing Checks** | 🟡 High | Runtime failures under load |
| **Cost/Performance** | 🟠 Medium | Higher bills, slower responses |
| **Documentation** | 🟢 Low | Developer confusion |

**Overall Assessment**: The implementation is architecturally sound but has **12 critical deployment blockers** that must be addressed before production use. Most issues are configuration-related rather than code logic issues.

---

## Recommended Next Steps

1. **Immediate** (Before Deployment):
   - Fix all 🔴 Critical issues (1-12)
   - Test with staging environment
   - Run smoke tests

2. **Short-term** (First Week):
   - Fix all 🟡 High issues (13-27)
   - Set up monitoring and alerting
   - Document runbooks

3. **Medium-term** (First Month):
   - Address 🟠 Medium issues (28-34)
   - Optimize costs based on usage
   - Add integration tests with real GCP

4. **Long-term** (Ongoing):
   - Monitor and tune performance
   - Review and reduce costs quarterly
   - Keep dependencies updated

---

**Audit Completed**: Ready for remediation phase.
