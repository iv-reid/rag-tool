# Google Cloud Deployment Guide - Minimal Cost Strategy

## Overview

This guide provides **3 deployment options** for running Stream Lakehouse RAG on Google Cloud Platform with cost optimization.

---

## **OPTION 1: Single VM Deployment (Cheapest: $50-80/month)**

### Use Case
- Development/testing
- Low traffic (<100 req/min)
- Learning/POC phase
- No high availability required

### Architecture
```
┌──────────────────────────────────────┐
│  Google Compute Engine (GCE) VM     │
│  e2-standard-4 (4 vCPU, 16 GB RAM)  │
│                                      │
│  Docker Compose (15 containers)     │
│  - All services                      │
│  - All infrastructure               │
└──────────────────────────────────────┘
```

### Deployment Steps

#### 1. Create VM with startup script

```bash
# Create VM
gcloud compute instances create stream-lakehouse \
  --zone=us-central1-a \
  --machine-type=e2-standard-4 \
  --boot-disk-size=100GB \
  --boot-disk-type=pd-standard \
  --image-family=ubuntu-2204-lts \
  --image-project=ubuntu-os-cloud \
  --tags=http-server,https-server,lakehouse \
  --metadata=startup-script='#!/bin/bash
    # Install Docker
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh

    # Install Docker Compose
    curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose

    # Setup swap (helps with memory)
    fallocate -l 8G /swapfile
    chmod 600 /swapfile
    mkswap /swapfile
    swapon /swapfile
    echo "/swapfile swap swap defaults 0 0" >> /etc/fstab
  '

# Create firewall rules
gcloud compute firewall-rules create lakehouse-api \
  --direction=INGRESS \
  --action=ALLOW \
  --rules=tcp:8000,tcp:8001,tcp:9000,tcp:3000,tcp:3002 \
  --source-ranges=0.0.0.0/0 \
  --target-tags=lakehouse

gcloud compute firewall-rules create lakehouse-monitoring \
  --direction=INGRESS \
  --action=ALLOW \
  --rules=tcp:9090,tcp:3001 \
  --source-ranges=YOUR_IP/32 \
  --target-tags=lakehouse
```

#### 2. Deploy application

```bash
# SSH into VM
gcloud compute ssh stream-lakehouse --zone=us-central1-a

# Clone repo
git clone https://github.com/your-org/stream-lakehouse-rag.git
cd stream-lakehouse-rag

# Create production .env
cat > .env << EOF
# Environment
ENVIRONMENT=production
LOG_LEVEL=INFO
JSON_LOGS=true

# Security
JWT_SECRET=$(openssl rand -base64 64)
JWT_ALGORITHM=HS256

# CORS (replace with your domain)
CORS_ORIGINS=https://yourdomain.com,https://admin.yourdomain.com

# Database
MATERIALIZE_DSN=postgresql://materialize@materialize:6875/materialize
MATERIALIZE_POOL_MIN=5
MATERIALIZE_POOL_MAX=20

# Kafka
KAFKA_BROKERS=redpanda:9092

# RAG
QDRANT_URL=http://qdrant:6333
LLM_BASE_URL=http://ollama:11434
LLM_MODEL=llama3.2
EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2

# Caching
CACHE_ENABLED=true
CACHE_TTL_SECONDS=30
EOF

# Start all services
docker-compose up -d

# Initialize infrastructure
./scripts/init.sh

# Check health
curl http://localhost:8000/health  # Command API
curl http://localhost:8001/health  # Read API
curl http://localhost:9000/health  # RAG API
```

#### 3. Setup domain (optional)

```bash
# Reserve static IP
gcloud compute addresses create stream-lakehouse-ip --region=us-central1

# Get IP address
gcloud compute addresses describe stream-lakehouse-ip --region=us-central1 --format="value(address)"

# Point your domain DNS to this IP (in your DNS provider)
# A record: api.yourdomain.com -> <IP>
```

### Cost Breakdown (Option 1)

| Resource | Specs | Cost/Month |
|----------|-------|------------|
| **VM (Standard)** | e2-standard-4 | $120 |
| **VM (Preemptible)** | e2-standard-4 | $48 |
| **Persistent Disk** | 100 GB SSD | $17 |
| **Egress** | ~10 GB | $1 |
| **Total (Preemptible)** | | **$66/month** |
| **Total (Standard)** | | **$138/month** |

**To reduce costs further:**
- Use Spot VM (preemptible): Save 70%
- Schedule shutdown during off-hours: Save 50%
- Use e2-medium (2 vCPU, 4 GB) for testing: $24/month

---

## **OPTION 2: Hybrid Managed Services (Recommended: $100-150/month)**

### Use Case
- Production workloads
- Need reliability & auto-scaling
- Reduce operational overhead
- 1,000+ req/min

### Architecture Changes

#### Replace Infrastructure Components

| Current | Replace With | Reason |
|---------|--------------|--------|
| **Redpanda (Kafka)** | **Pub/Sub** | Serverless, $0.40/million msgs |
| **Materialize** | **BigQuery + Dataflow** | Managed streaming SQL |
| **Qdrant** | **Vertex AI Vector Search** | Managed vector DB |
| **Ollama (Local LLM)** | **Vertex AI Gemini** | Managed LLM inference |
| **5 Backend Services** | **Cloud Run** | Auto-scaling containers |
| **2 Frontend Apps** | **Firebase Hosting** | CDN + static hosting |
| **Prometheus/Grafana** | **Cloud Monitoring** | Native GCP monitoring |

### Required Code Changes

#### 1. Replace Kafka with Pub/Sub

**Create new adapter:** `libs/eventbus/pubsub_adapter.py`

```python
"""Pub/Sub adapter for event bus."""
from google.cloud import pubsub_v1
from libs.schemas.events import EventEnvelope
import json

class PubSubEventBus:
    """Pub/Sub implementation of event bus."""

    def __init__(self, project_id: str):
        self.project_id = project_id
        self.publisher = pubsub_v1.PublisherClient()
        self.subscriber = pubsub_v1.SubscriberClient()

    async def publish(self, topic: str, event: EventEnvelope) -> None:
        """Publish event to Pub/Sub topic."""
        topic_path = self.publisher.topic_path(self.project_id, topic)
        message_data = json.dumps(event.model_dump(), default=str).encode('utf-8')
        future = self.publisher.publish(topic_path, message_data)
        await future.result()  # Wait for publish confirmation

    def subscribe(self, subscription: str, callback):
        """Subscribe to Pub/Sub subscription."""
        subscription_path = self.subscriber.subscription_path(
            self.project_id, subscription
        )
        streaming_pull_future = self.subscriber.subscribe(
            subscription_path, callback=callback
        )
        return streaming_pull_future
```

**Update Command API:** `services/api_command/main.py`

```python
# Replace Kafka producer with Pub/Sub
from libs.eventbus.pubsub_adapter import PubSubEventBus

# Initialize
event_bus = PubSubEventBus(project_id=os.getenv("GCP_PROJECT_ID"))

# In command handlers
await event_bus.publish(topic="domain-events", event=event_envelope)
```

#### 2. Replace Materialize with BigQuery + Dataflow

**Create BigQuery tables instead of Materialize views:**

```sql
-- Create dataset
CREATE SCHEMA IF NOT EXISTS `your-project.agency_os`;

-- Create events table
CREATE TABLE `your-project.agency_os.domain_events` (
  event_id STRING NOT NULL,
  event_type STRING NOT NULL,
  occurred_at TIMESTAMP NOT NULL,
  aggregate_type STRING NOT NULL,
  aggregate_id STRING NOT NULL,
  aggregate_version INT64 NOT NULL,
  data JSON NOT NULL,
  account_id STRING,
  privacy_level STRING
);

-- Create materialized view (refreshed every 5 seconds)
CREATE MATERIALIZED VIEW `your-project.agency_os.mv_pipeline` AS
SELECT
  account_id,
  JSON_VALUE(data.stage) as stage,
  COUNT(*) as opportunity_count,
  SUM(CAST(JSON_VALUE(data.estimated_value) AS FLOAT64)) as total_value
FROM `your-project.agency_os.domain_events`
WHERE event_type = 'opportunity.created' OR event_type = 'opportunity.stage_changed'
GROUP BY account_id, stage;
```

**Update Read API:** `services/api_read/db.py`

```python
"""BigQuery connection for Read API."""
from google.cloud import bigquery

class BigQueryClient:
    """BigQuery client for reading materialized views."""

    def __init__(self):
        self.client = bigquery.Client()

    async def fetch_pipeline(self, account_id: str = None):
        """Fetch pipeline data from BigQuery."""
        query = """
            SELECT * FROM `your-project.agency_os.mv_pipeline`
            WHERE (@account_id IS NULL OR account_id = @account_id)
        """
        job_config = bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter("account_id", "STRING", account_id)
            ]
        )
        results = self.client.query(query, job_config=job_config)
        return [dict(row) for row in results]
```

#### 3. Replace Qdrant with Vertex AI Vector Search

**Update Embedder Service:** `services/embedder_enhanced/vector_store.py`

```python
"""Vertex AI Vector Search adapter."""
from google.cloud import aiplatform

class VertexVectorStore:
    """Vertex AI Vector Search implementation."""

    def __init__(self, index_endpoint_id: str):
        aiplatform.init(project=os.getenv("GCP_PROJECT_ID"))
        self.index_endpoint = aiplatform.MatchingEngineIndexEndpoint(index_endpoint_id)

    async def upsert_vectors(self, vectors: list[dict]) -> None:
        """Upsert vectors to Vertex AI index."""
        # Batch upsert vectors
        datapoints = [
            aiplatform.matching_engine.matching_engine_index_endpoint.Datapoint(
                datapoint_id=v["id"],
                feature_vector=v["embedding"],
                restricts=[
                    {"namespace": "account_id", "allow_list": [v["account_id"]]},
                    {"namespace": "privacy_level", "allow_list": [v["privacy_level"]]}
                ]
            )
            for v in vectors
        ]
        await self.index_endpoint.upsert_datapoints(datapoints=datapoints)
```

#### 4. Replace Ollama with Vertex AI Gemini

**Update RAG Service:** `services/rag_enhanced/llm.py`

```python
"""Vertex AI LLM adapter."""
import vertexai
from vertexai.preview.generative_models import GenerativeModel

class VertexLLM:
    """Vertex AI Gemini LLM."""

    def __init__(self, model_name: str = "gemini-1.5-flash"):
        vertexai.init(project=os.getenv("GCP_PROJECT_ID"))
        self.model = GenerativeModel(model_name)

    async def generate_stream(self, prompt: str, context: str):
        """Generate streaming response."""
        full_prompt = f"Context:\n{context}\n\nQuestion: {prompt}"
        response = self.model.generate_content(
            full_prompt,
            stream=True,
            generation_config={"temperature": 0.7, "max_output_tokens": 2048}
        )
        for chunk in response:
            yield chunk.text
```

#### 5. Deploy to Cloud Run

**Create Cloud Run deployment script:** `deploy_cloud_run.sh`

```bash
#!/bin/bash
set -e

PROJECT_ID="your-gcp-project"
REGION="us-central1"

# Deploy Command API
gcloud run deploy api-command \
  --source services/api_command \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 10 \
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID,ENVIRONMENT=production"

# Deploy Read API
gcloud run deploy api-read \
  --source services/api_read \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --memory 1Gi \
  --cpu 1 \
  --min-instances 0 \
  --max-instances 10 \
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID,ENVIRONMENT=production"

# Deploy RAG Service
gcloud run deploy rag-enhanced \
  --source services/rag_enhanced \
  --region $REGION \
  --platform managed \
  --allow-unauthenticated \
  --memory 2Gi \
  --cpu 2 \
  --min-instances 0 \
  --max-instances 5 \
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID,ENVIRONMENT=production"

# Deploy Embedder as Cloud Run Job (background worker)
gcloud run jobs create embedder-enhanced \
  --source services/embedder_enhanced \
  --region $REGION \
  --memory 2Gi \
  --cpu 2 \
  --max-retries 3 \
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID"

# Deploy Saga Worker as Cloud Run Job
gcloud run jobs create saga-worker \
  --source services/sagas \
  --region $REGION \
  --memory 1Gi \
  --cpu 1 \
  --max-retries 3 \
  --set-env-vars "GCP_PROJECT_ID=$PROJECT_ID"
```

#### 6. Deploy Frontend to Firebase Hosting

```bash
# Install Firebase CLI
npm install -g firebase-tools

# Login
firebase login

# Initialize Firebase in your project
cd apps/client-portal
firebase init hosting

# Deploy
firebase deploy --only hosting:client-portal

# Same for admin-portal
cd ../admin-portal
firebase init hosting
firebase deploy --only hosting:admin-portal
```

### Infrastructure Setup (Terraform)

**Create `terraform/main.tf`:**

```hcl
terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# Pub/Sub Topics
resource "google_pubsub_topic" "domain_events" {
  name = "domain-events"
}

resource "google_pubsub_subscription" "embedder_sub" {
  name  = "embedder-subscription"
  topic = google_pubsub_topic.domain_events.name

  ack_deadline_seconds = 60
  message_retention_duration = "604800s"  # 7 days
}

# BigQuery Dataset
resource "google_bigquery_dataset" "agency_os" {
  dataset_id = "agency_os"
  location   = var.region
}

# Vertex AI Vector Search Index
resource "google_vertex_ai_index" "documents" {
  display_name = "document-embeddings"
  index_update_method = "STREAM_UPDATE"

  metadata {
    contents_delta_uri = "gs://${var.project_id}-vectors/deltas"
    config {
      dimensions = 384  # all-MiniLM-L6-v2 dimensions
      approximate_neighbors_count = 150
      shard_size = "SHARD_SIZE_SMALL"
      distance_measure_type = "DOT_PRODUCT_DISTANCE"
    }
  }
}

# Cloud Run Services (command API, read API, RAG)
resource "google_cloud_run_service" "api_command" {
  name     = "api-command"
  location = var.region

  template {
    spec {
      containers {
        image = "gcr.io/${var.project_id}/api-command:latest"

        resources {
          limits = {
            memory = "1Gi"
            cpu    = "1000m"
          }
        }

        env {
          name  = "GCP_PROJECT_ID"
          value = var.project_id
        }
      }
    }
  }

  traffic {
    percent         = 100
    latest_revision = true
  }
}

# Allow unauthenticated access
resource "google_cloud_run_service_iam_member" "api_command_public" {
  service  = google_cloud_run_service.api_command.name
  location = google_cloud_run_service.api_command.location
  role     = "roles/run.invoker"
  member   = "allUsers"
}

# Output service URLs
output "api_command_url" {
  value = google_cloud_run_service.api_command.status[0].url
}
```

### Cost Breakdown (Option 2)

| Service | Usage | Cost/Month |
|---------|-------|------------|
| **Cloud Run** (5 services) | 1M requests, 500 vCPU-hours | $15 |
| **Pub/Sub** | 10M messages | $4 |
| **BigQuery** | 100 GB storage, 1 TB queries | $35 |
| **Vertex AI Vector Search** | 100K queries, 1M vectors | $25 |
| **Vertex AI Gemini Flash** | 10M input tokens, 2M output | $20 |
| **Firebase Hosting** | 10 GB transfer | $2 |
| **Cloud Storage** | 50 GB | $1 |
| **Cloud Monitoring** | Free tier | $0 |
| **Total** | | **~$102/month** |

**Cost scaling:**
- Light traffic (<100K req/month): $30-50/month
- Medium traffic (1M req/month): $100-150/month
- Heavy traffic (10M req/month): $300-500/month

---

## **OPTION 3: Full Serverless (Most Scalable: $50-200/month)**

### Use Case
- Unpredictable traffic
- Pay-per-use model
- Zero maintenance
- Global scale

### Architecture
```
Cloud Functions (event handlers)
    ↓
Firestore (event store)
    ↓
BigQuery (analytics)
    ↓
Firebase Hosting (frontend)
```

### Changes Required
- **Major refactor:** Event handlers → Cloud Functions
- **Database:** Firestore instead of event log
- **API:** Firebase Functions (HTTP triggers)
- **Auth:** Firebase Authentication
- **Frontend:** Firebase Hosting + Firestore SDK

**Effort:** 2-3 weeks of refactoring

---

## **Comparison Table**

| Aspect | Option 1 (VM) | Option 2 (Hybrid) | Option 3 (Serverless) |
|--------|---------------|-------------------|----------------------|
| **Cost (low traffic)** | $50-80 | $50-100 | $20-50 |
| **Cost (medium traffic)** | $50-80 | $100-150 | $100-200 |
| **Scalability** | Manual | Auto (Cloud Run) | Unlimited |
| **Reliability** | Single VM | 99.95% SLA | 99.95% SLA |
| **Code Changes** | None | Medium (2-3 days) | High (2-3 weeks) |
| **Operational Overhead** | High | Low | Minimal |
| **Time to Deploy** | 1 hour | 1-2 days | 2-3 weeks |
| **Event Sourcing** | ✅ Full | ✅ Full | ⚠️ Limited |
| **Materialize Views** | ✅ Real-time | ⚠️ Near real-time | ⚠️ Eventual |
| **LLM Performance** | ⚠️ Slow (CPU) | ✅ Fast (managed) | ✅ Fast (managed) |

---

## **Recommendation**

### For Immediate Deployment (This Week)
→ **Use Option 1 (Single VM)**
- Start with e2-standard-4 (preemptible) = $66/month
- Deploy in 1 hour with zero code changes
- Add Load Balancer + Auto-scaling later when needed

### For Production (Next 2-4 weeks)
→ **Use Option 2 (Hybrid Managed Services)**
- Invest 2-3 days refactoring infrastructure adapters
- Gain auto-scaling, reliability, and managed services
- Cost-effective at $100-150/month
- Keeps event sourcing architecture intact

### For Long-Term (Next Quarter)
→ **Gradually migrate to Option 3 (Full Serverless)**
- Lowest operational overhead
- Best cost efficiency at scale
- Most GCP-native solution

---

## **Quick Start: Deploy Option 1 Now (15 minutes)**

```bash
# 1. Create VM with Docker
gcloud compute instances create stream-lakehouse \
  --zone=us-central1-a \
  --machine-type=e2-standard-4 \
  --boot-disk-size=100GB \
  --image-family=ubuntu-2204-lts \
  --image-project=ubuntu-os-cloud \
  --tags=lakehouse \
  --preemptible

# 2. Create firewall
gcloud compute firewall-rules create lakehouse-api \
  --direction=INGRESS --action=ALLOW \
  --rules=tcp:8000,tcp:8001,tcp:9000,tcp:3000,tcp:3002 \
  --target-tags=lakehouse

# 3. SSH and deploy
gcloud compute ssh stream-lakehouse --zone=us-central1-a

# Install Docker (on VM)
curl -fsSL https://get.docker.com | sh
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Clone and start
git clone <your-repo>
cd stream-lakehouse-rag
docker-compose up -d

# Done! Access at http://<VM-IP>:8000
```

---

## **Next Steps**

1. **Choose deployment option** based on your timeline and budget
2. **Reserve a static IP** if using Option 1
3. **Setup SSL/TLS** with Let's Encrypt or Cloud Load Balancer
4. **Configure monitoring** with Cloud Monitoring
5. **Setup backups** for persistent data (Redpanda, Materialize, Qdrant)

---

## **Cost Optimization Tips**

1. **Use preemptible/spot VMs** → Save 70%
2. **Schedule shutdown** during off-hours → Save 50%
3. **Use Cloud CDN** for frontend → Reduce egress costs
4. **Enable response caching** → Reduce compute costs
5. **Use Gemini Flash instead of Pro** → Save 60% on LLM costs
6. **Compress logs** before sending to Cloud Logging
7. **Use sustained-use discounts** (automatic on GCE)

---

**Questions?** See comparison table above or reach out for specific deployment help.
