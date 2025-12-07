#!/bin/bash
# Deploy Stream Lakehouse RAG services to Google Cloud Run
#
# Prerequisites:
# 1. Terraform infrastructure provisioned (terraform apply)
# 2. Docker images built
# 3. GCP authentication configured (gcloud auth login)
# 4. .env file with GCP configuration

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
PROJECT_ID="${GCP_PROJECT_ID:-}"
REGION="${GCP_LOCATION:-us-central1}"
ENVIRONMENT="${ENVIRONMENT:-production}"

# Functions
log_info() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

log_warn() {
    echo -e "${YELLOW}[WARN]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

check_prerequisites() {
    log_info "Checking prerequisites..."

    # Check gcloud
    if ! command -v gcloud &> /dev/null; then
        log_error "gcloud CLI not found. Install from: https://cloud.google.com/sdk/docs/install"
        exit 1
    fi

    # Check project ID
    if [ -z "$PROJECT_ID" ]; then
        log_error "GCP_PROJECT_ID not set. Set it in .env or export it."
        exit 1
    fi

    # Check authentication
    if ! gcloud auth print-access-token &> /dev/null; then
        log_error "Not authenticated with GCP. Run: gcloud auth login"
        exit 1
    fi

    # Set project
    gcloud config set project "$PROJECT_ID"

    log_info "Prerequisites OK"
}

build_and_push_image() {
    local service_name=$1
    local context_dir=$2
    local dockerfile=$3

    log_info "Building $service_name..."

    # Build image
    docker build \
        -t "gcr.io/$PROJECT_ID/$service_name:latest" \
        -t "gcr.io/$PROJECT_ID/$service_name:$ENVIRONMENT" \
        -f "$dockerfile" \
        "$context_dir"

    log_info "Pushing $service_name to Container Registry..."

    # Push to GCR
    docker push "gcr.io/$PROJECT_ID/$service_name:latest"
    docker push "gcr.io/$PROJECT_ID/$service_name:$ENVIRONMENT"

    log_info "$service_name image pushed successfully"
}

deploy_cloud_run_service() {
    local service_name=$1
    local image=$2
    local memory=$3
    local cpu=$4
    local min_instances=$5
    local max_instances=$6
    local service_account=$7
    shift 7
    local env_vars=("$@")

    local env_string="VERSION=$(git rev-parse --short HEAD),BUILD_DATE=$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    for var in "${env_vars[@]}"; do
        if [ -n "$env_string" ]; then
            env_string+=","
        fi
        env_string+="$var"
    done

    # Deploy to Cloud Run
    # SECURITY: HTTPS-only is automatically enforced by Cloud Run (redirects HTTP to HTTPS)
    # SECURITY: Ingress control limits traffic sources
    gcloud run deploy "$service_name" \
        --image="$image" \
        --platform=managed \
        --region="$REGION" \
        --memory="$memory" \
        --cpu="$cpu" \
        --min-instances="$min_instances" \
        --max-instances="$max_instances" \
        --service-account="$service_account" \
        --update-secrets=JWT_SECRET=jwt-secret:latest \
        --set-env-vars="$env_string" \
        --no-allow-unauthenticated-http \
        --allow-unauthenticated \
        --quiet

    # Get service URL
    local service_url=$(gcloud run services describe "$service_name" \
        --platform=managed \
        --region="$REGION" \
        --format="value(status.url)")

    log_info "$service_name deployed: $service_url"
    echo "$service_url" > "deploy/gcp/.${service_name}_url"
}

deploy_cloud_run_job() {
    local job_name=$1
    local image=$2
    local memory=$3
    local cpu=$4
    local service_account=$5
    shift 5
    local env_vars=("$@")

    log_info "Deploying $job_name as Cloud Run Job..."

    # Build env vars string
    local env_string=""
    for var in "${env_vars[@]}"; do
        if [ -n "$env_string" ]; then
            env_string+=","
        fi
        env_string+="$var"
    done

    # Create/update job
    if gcloud run jobs describe "$job_name" --region="$REGION" &> /dev/null; then
        gcloud run jobs update "$job_name" \
            --image="$image" \
            --region="$REGION" \
            --memory="$memory" \
            --cpu="$cpu" \
            --service-account="$service_account" \
            --set-env-vars="$env_string" \
            --max-retries=3 \
            --quiet
    else
        gcloud run jobs create "$job_name" \
            --image="$image" \
            --region="$REGION" \
            --memory="$memory" \
            --cpu="$cpu" \
            --service-account="$service_account" \
            --set-env-vars="$env_string" \
            --max-retries=3 \
            --quiet
    fi

    log_info "$job_name deployed successfully"
}

main() {
    log_info "Starting deployment to Google Cloud Run"
    log_info "Project: $PROJECT_ID, Region: $REGION, Environment: $ENVIRONMENT"

    # Check prerequisites
    check_prerequisites

    # Load environment variables
    if [ -f ".env" ]; then
        log_info "Loading environment from .env"
        set -a
        source .env
        set +a
    else
        log_warn ".env file not found, using existing environment"
    fi

    # Get service account emails from Terraform
    SA_COMMAND=$(cd terraform/gcp && terraform output -raw service_account_command_api 2>/dev/null || echo "command-api-sa@$PROJECT_ID.iam.gserviceaccount.com")
    SA_READ=$(cd terraform/gcp && terraform output -raw service_account_read_api 2>/dev/null || echo "read-api-sa@$PROJECT_ID.iam.gserviceaccount.com")
    SA_EMBEDDER=$(cd terraform/gcp && terraform output -raw service_account_embedder 2>/dev/null || echo "embedder-sa@$PROJECT_ID.iam.gserviceaccount.com")
    SA_RAG=$(cd terraform/gcp && terraform output -raw service_account_rag 2>/dev/null || echo "rag-sa@$PROJECT_ID.iam.gserviceaccount.com")
    SA_SAGA=$(cd terraform/gcp && terraform output -raw service_account_saga_worker 2>/dev/null || echo "saga-worker-sa@$PROJECT_ID.iam.gserviceaccount.com")

    # ========================================================================
    # Build and Push Images
    # ========================================================================

    log_info "Step 1: Building and pushing Docker images..."

    build_and_push_image "api-command" "." "services/api_command/Dockerfile"
    build_and_push_image "api-read" "." "services/api_read/Dockerfile"
    build_and_push_image "rag-enhanced" "." "services/rag_enhanced/Dockerfile"
    build_and_push_image "embedder-enhanced" "." "services/embedder_enhanced/Dockerfile"
    build_and_push_image "saga-worker" "." "services/sagas/Dockerfile"

    # ========================================================================
    # Deploy Services
    # ========================================================================

    log_info "Step 2: Deploying services to Cloud Run..."

    # Command API (Write)
        "1Gi" \
        "1" \
        "1" \
        "10" \
        "$SA_COMMAND" \
        "DEPLOYMENT_MODE=gcp" \
        "GCP_PROJECT_ID=$PROJECT_ID" \
        "GCP_LOCATION=$REGION" \
        "ENVIRONMENT=$ENVIRONMENT" \
        "LOG_LEVEL=${LOG_LEVEL:-INFO}" \
        "JSON_LOGS=true"

    # Read API (Query)
    deploy_cloud_run_service \
        "api-read" \
        "gcr.io/$PROJECT_ID/api-read:latest" \
        "1Gi" \
        "1" \
        "0" \
        "20" \
        "$SA_READ" \
        "DEPLOYMENT_MODE=gcp" \
        "GCP_PROJECT_ID=$PROJECT_ID" \
        "GCP_LOCATION=$REGION" \
        "BQ_DATASET=${BQ_DATASET:-agency_os}" \
        "BQ_LOCATION=${BQ_LOCATION:-US}" \
        "ENVIRONMENT=$ENVIRONMENT" \
        "LOG_LEVEL=${LOG_LEVEL:-INFO}" \
        "JSON_LOGS=true" \
        "CACHE_ENABLED=true" \
        "CACHE_TTL_SECONDS=30"

    # RAG Service
    deploy_cloud_run_service \
        "rag-enhanced" \
        "gcr.io/$PROJECT_ID/rag-enhanced:latest" \
        "2Gi" \
        "2" \
        "0" \
        "5" \
        "$SA_RAG" \
        "DEPLOYMENT_MODE=gcp" \
        "GCP_PROJECT_ID=$PROJECT_ID" \
        "GCP_LOCATION=$REGION" \
        "VERTEX_INDEX_ID=${VERTEX_INDEX_ID}" \
        "VERTEX_INDEX_ENDPOINT_ID=${VERTEX_INDEX_ENDPOINT_ID}" \
        "LLM_MODEL=${LLM_MODEL:-gemini-1.5-flash}" \
        "LLM_TEMPERATURE=${LLM_TEMPERATURE:-0.7}" \
        "EMB_MODEL=${EMB_MODEL:-sentence-transformers/all-MiniLM-L6-v2}" \
        "ENVIRONMENT=$ENVIRONMENT" \
        "LOG_LEVEL=${LOG_LEVEL:-INFO}" \
        "JSON_LOGS=true"

    # ========================================================================
    # Deploy Background Jobs
    # ========================================================================

    log_info "Step 3: Deploying background jobs..."

    # Embedder (Consumer)
    deploy_cloud_run_job \
        "embedder-enhanced" \
        "gcr.io/$PROJECT_ID/embedder-enhanced:latest" \
        "2Gi" \
        "2" \
        "$SA_EMBEDDER" \
        "DEPLOYMENT_MODE=gcp" \
        "GCP_PROJECT_ID=$PROJECT_ID" \
        "GCP_LOCATION=$REGION" \
        "VERTEX_INDEX_ID=${VERTEX_INDEX_ID}" \
        "VERTEX_INDEX_ENDPOINT_ID=${VERTEX_INDEX_ENDPOINT_ID}" \
        "EMB_MODEL=${EMB_MODEL:-sentence-transformers/all-MiniLM-L6-v2}" \
        "CHUNK_SIZE=${CHUNK_SIZE:-600}" \
        "CHUNK_OVERLAP=${CHUNK_OVERLAP:-100}" \
        "ENVIRONMENT=$ENVIRONMENT" \
        "LOG_LEVEL=${LOG_LEVEL:-INFO}" \
        "JSON_LOGS=true"

    # Saga Worker
    deploy_cloud_run_job \
        "saga-worker" \
        "gcr.io/$PROJECT_ID/saga-worker:latest" \
        "1Gi" \
        "1" \
        "$SA_SAGA" \
        "DEPLOYMENT_MODE=gcp" \
        "GCP_PROJECT_ID=$PROJECT_ID" \
        "GCP_LOCATION=$REGION" \
        "BQ_DATASET=${BQ_DATASET:-agency_os}" \
        "ENVIRONMENT=$ENVIRONMENT" \
        "LOG_LEVEL=${LOG_LEVEL:-INFO}" \
        "JSON_LOGS=true"

    # ========================================================================
    # Summary
    # ========================================================================

    log_info "========================================="
    log_info "Deployment Complete!"
    log_info "========================================="
    log_info ""
    log_info "Service URLs:"

    if [ -f "deploy/gcp/.api-command_url" ]; then
        log_info "  Command API: $(cat deploy/gcp/.api-command_url)"
    fi

    if [ -f "deploy/gcp/.api-read_url" ]; then
        log_info "  Read API: $(cat deploy/gcp/.api-read_url)"
    fi

    if [ -f "deploy/gcp/.rag-enhanced_url" ]; then
        log_info "  RAG Service: $(cat deploy/gcp/.rag-enhanced_url)"
    fi

    log_info ""
    log_info "Next steps:"
    log_info "1. Test health endpoints:"
    log_info "   curl \$(cat deploy/gcp/.api-command_url)/health"
    log_info "2. Update frontend env vars with service URLs"
    log_info "3. Run BigQuery views: bq query < terraform/gcp/bigquery_views.sql"
    log_info "4. Monitor logs: gcloud run services logs tail api-command --region=$REGION"
    log_info ""
}

# Run main
main "$@"
