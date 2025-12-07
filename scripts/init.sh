#!/bin/bash
#
# Agency OS - Complete Initialization Script
#
# Automated setup for development environment
# Based on v2-ops-execution-plan.md Appendix A and Task 4.3
#

set -e  # Exit on error

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'  # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
MATERIALIZE_HOST="${MATERIALIZE_HOST:-localhost}"
MATERIALIZE_PORT="${MATERIALIZE_PORT:-6875}"
MATERIALIZE_USER="${MATERIALIZE_USER:-materialize}"
MATERIALIZE_DB="${MATERIALIZE_DB:-materialize}"

echo -e "${BLUE}"
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║                                                           ║"
echo "║         Agency OS v2.0 - Initialization Script           ║"
echo "║                                                           ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo -e "${NC}"
echo ""

# Step 1: Check Prerequisites
echo -e "${GREEN}[1/8] Checking prerequisites...${NC}"

check_command() {
    if ! command -v "$1" &> /dev/null; then
        echo -e "${RED}  ✗ $1 not found${NC}"
        echo "    Install it and try again"
        exit 1
    fi
    echo -e "${GREEN}  ✓ $1${NC}"
}

check_command docker
check_command make
check_command psql

# Check if Docker daemon is running
if ! docker info &> /dev/null; then
    echo -e "${RED}  ✗ Docker daemon is not running${NC}"
    echo "    Start Docker and try again"
    exit 1
fi
echo -e "${GREEN}  ✓ Docker daemon running${NC}"

# Step 2: Start Services
echo -e "\n${GREEN}[2/8] Starting services with Docker Compose...${NC}"

cd "$PROJECT_ROOT"

if docker compose ps | grep -q "Up"; then
    echo -e "${YELLOW}  ! Services already running${NC}"
    read -p "    Restart services? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}  Restarting...${NC}"
        make down
        make up
    fi
else
    echo -e "${YELLOW}  Starting all services...${NC}"
    make up
fi

# Wait for services to be ready
echo -e "${YELLOW}  Waiting for services to be healthy...${NC}"
sleep 10

# Check service health
echo -e "\n${GREEN}  Checking service health:${NC}"

check_service() {
    local service=$1
    local url=$2
    local max_attempts=30
    local attempt=0

    while [ $attempt -lt $max_attempts ]; do
        if curl -sf "$url" > /dev/null 2>&1; then
            echo -e "${GREEN}    ✓ $service is healthy${NC}"
            return 0
        fi
        attempt=$((attempt + 1))
        sleep 2
    done

    echo -e "${RED}    ✗ $service failed to start${NC}"
    return 1
}

check_service "Redpanda" "http://localhost:9644/v1/cluster/health_overview" || true
check_service "Materialize" "http://localhost:6876/api/sql" || true
check_service "Qdrant" "http://localhost:6333/health" || true

# Step 3: Create Kafka Topics
echo -e "\n${GREEN}[3/8] Creating Kafka topics...${NC}"

if [ -f "$SCRIPT_DIR/setup-kafka-topics.sh" ]; then
    bash "$SCRIPT_DIR/setup-kafka-topics.sh"
else
    echo -e "${YELLOW}  ! setup-kafka-topics.sh not found, skipping${NC}"
fi

# Step 4: Run Materialize Sources (in order)
echo -e "\n${GREEN}[4/8] Running Materialize sources...${NC}"

run_sql_file() {
    local file=$1
    local filename=$(basename "$file")

    if [ ! -f "$file" ]; then
        echo -e "${YELLOW}    ! $filename not found, skipping${NC}"
        return 0
    fi

    echo -e "${YELLOW}    Running $filename...${NC}"

    if psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" -f "$file" > /dev/null 2>&1; then
        echo -e "${GREEN}    ✓ $filename${NC}"
    else
        echo -e "${RED}    ✗ $filename failed${NC}"
        echo "      Check file: $file"
        return 1
    fi
}

echo -e "${YELLOW}  Setting up Kafka connection...${NC}"
run_sql_file "$PROJECT_ROOT/mz/sources/01_kafka_connection.sql"

echo -e "${YELLOW}  Creating domain sources...${NC}"
run_sql_file "$PROJECT_ROOT/mz/sources/02_crm_sources.sql"
run_sql_file "$PROJECT_ROOT/mz/sources/03_sales_sources.sql"
run_sql_file "$PROJECT_ROOT/mz/sources/04_pm_sources.sql"
run_sql_file "$PROJECT_ROOT/mz/sources/05_finance_sources.sql"

# Step 5: Run Materialize Views (in order)
echo -e "\n${GREEN}[5/8] Running Materialize views...${NC}"

echo -e "${YELLOW}  Creating materialized views...${NC}"
run_sql_file "$PROJECT_ROOT/mz/views/01_pipeline_view.sql"
run_sql_file "$PROJECT_ROOT/mz/views/02_project_health_view.sql"
run_sql_file "$PROJECT_ROOT/mz/views/03_ar_aging_view.sql"
run_sql_file "$PROJECT_ROOT/mz/views/04_client_portal_view.sql"
run_sql_file "$PROJECT_ROOT/mz/views/05_aggregate_latest_state.sql"

# Step 6: Run Materialize Migrations
echo -e "\n${GREEN}[6/8] Running Materialize migrations...${NC}"

if [ -d "$PROJECT_ROOT/mz/migrations" ]; then
    for migration in "$PROJECT_ROOT/mz/migrations"/*.sql; do
        if [ -f "$migration" ]; then
            run_sql_file "$migration"
        fi
    done
else
    echo -e "${YELLOW}  ! No migrations directory found${NC}"
fi

# Step 7: Pull Ollama Models
echo -e "\n${GREEN}[7/8] Pulling Ollama models...${NC}"

OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.1}"

if docker ps | grep -q ollama; then
    echo -e "${YELLOW}  Pulling model: $OLLAMA_MODEL${NC}"

    if docker exec stream-lakehouse-ollama ollama list | grep -q "$OLLAMA_MODEL"; then
        echo -e "${GREEN}    ✓ Model '$OLLAMA_MODEL' already downloaded${NC}"
    else
        echo -e "${YELLOW}    Downloading $OLLAMA_MODEL (this may take a while)...${NC}"
        docker exec stream-lakehouse-ollama ollama pull "$OLLAMA_MODEL"
        echo -e "${GREEN}    ✓ Model '$OLLAMA_MODEL' downloaded${NC}"
    fi
else
    echo -e "${YELLOW}  ! Ollama container not running, skipping${NC}"
fi

# Step 8: Verify Setup
echo -e "\n${GREEN}[8/8] Verifying setup...${NC}"

# Check Kafka topics
echo -e "${YELLOW}  Checking Kafka topics...${NC}"
TOPIC_COUNT=$(docker exec stream-lakehouse-redpanda rpk topic list 2>/dev/null | wc -l || echo "0")
echo -e "${GREEN}    ✓ $TOPIC_COUNT topics created${NC}"

# Check Materialize sources
echo -e "${YELLOW}  Checking Materialize sources...${NC}"
SOURCE_COUNT=$(psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" -t -c "SELECT COUNT(*) FROM mz_sources WHERE name NOT LIKE 'mz_%';" 2>/dev/null | tr -d ' ' || echo "0")
echo -e "${GREEN}    ✓ $SOURCE_COUNT sources created${NC}"

# Check Materialize views
echo -e "${YELLOW}  Checking Materialize views...${NC}"
VIEW_COUNT=$(psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" -t -c "SELECT COUNT(*) FROM mz_materialized_views WHERE name LIKE 'mv_%';" 2>/dev/null | tr -d ' ' || echo "0")
echo -e "${GREEN}    ✓ $VIEW_COUNT materialized views created${NC}"

# Check Qdrant collections
echo -e "${YELLOW}  Checking Qdrant...${NC}"
if curl -sf http://localhost:6333/collections > /dev/null 2>&1; then
    echo -e "${GREEN}    ✓ Qdrant API accessible${NC}"
else
    echo -e "${YELLOW}    ! Qdrant API not accessible${NC}"
fi

# Summary
echo -e "\n${BLUE}"
echo "╔═══════════════════════════════════════════════════════════╗"
echo "║                                                           ║"
echo "║              ✓ Initialization Complete!                  ║"
echo "║                                                           ║"
echo "╚═══════════════════════════════════════════════════════════╝"
echo -e "${NC}"

echo -e "\n${GREEN}Service URLs:${NC}"
echo "  • API (Command):      http://localhost:8000"
echo "  • API (Read):         http://localhost:8001"
echo "  • RAG Service:        http://localhost:9000"
echo "  • Redpanda Console:   http://localhost:8080"
echo "  • Grafana:            http://localhost:3001 (admin/admin)"
echo "  • Prometheus:         http://localhost:9090"
echo "  • Qdrant:             http://localhost:6333"
echo "  • Ollama:             http://localhost:11434"

echo -e "\n${GREEN}Quick Commands:${NC}"
echo "  • View logs:          make logs"
echo "  • Stop services:      make down"
echo "  • Run tests:          make test"
echo "  • Check health:       make health"
echo "  • Seed data:          make seed"

echo -e "\n${GREEN}Next Steps:${NC}"
echo "  1. Seed test data:    make seed"
echo "  2. Check API docs:    open http://localhost:8000/docs"
echo "  3. View dashboards:   open http://localhost:3001"
echo ""

echo -e "${BLUE}Happy coding! 🚀${NC}"
echo ""
