#!/bin/bash
# Saga Worker Deployment Verification Script
#
# This script verifies that the saga worker is properly configured and can be deployed.
# Run this before deploying the saga worker to production.

set -e

echo "🔍 Saga Worker Deployment Verification"
echo "========================================"
echo ""

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check 1: Verify Dockerfile exists
echo "📋 Check 1: Dockerfile exists..."
if [ -f "services/sagas/Dockerfile" ]; then
    echo -e "${GREEN}✓${NC} services/sagas/Dockerfile found"
else
    echo -e "${RED}✗${NC} services/sagas/Dockerfile not found"
    exit 1
fi

# Check 2: Verify main.py exists
echo "📋 Check 2: Main entry point exists..."
if [ -f "services/sagas/main.py" ]; then
    echo -e "${GREEN}✓${NC} services/sagas/main.py found"
else
    echo -e "${RED}✗${NC} services/sagas/main.py not found"
    exit 1
fi

# Check 3: Verify worker.py exists
echo "📋 Check 3: Worker implementation exists..."
if [ -f "services/sagas/worker.py" ]; then
    echo -e "${GREEN}✓${NC} services/sagas/worker.py found"
else
    echo -e "${RED}✗${NC} services/sagas/worker.py not found"
    exit 1
fi

# Check 4: Verify sagas exist
echo "📋 Check 4: Saga implementations exist..."
if [ -f "services/sagas/contract_signing_saga.py" ] && [ -f "services/sagas/deliverable_workflow.py" ]; then
    echo -e "${GREEN}✓${NC} ContractSigningSaga and DeliverableWorkflow found"
else
    echo -e "${RED}✗${NC} Saga implementations not found"
    exit 1
fi

# Check 5: Verify docker-compose includes saga-worker
echo "📋 Check 5: Docker Compose configuration..."
if grep -q "saga-worker:" docker-compose.yml; then
    echo -e "${GREEN}✓${NC} saga-worker service found in docker-compose.yml"
else
    echo -e "${RED}✗${NC} saga-worker service not found in docker-compose.yml"
    exit 1
fi

# Check 6: Verify Materialize migration exists
echo "📋 Check 6: Materialize migration exists..."
if [ -f "mz/migrations/01_saga_state.sql" ]; then
    echo -e "${GREEN}✓${NC} mz/migrations/01_saga_state.sql found"
else
    echo -e "${RED}✗${NC} mz/migrations/01_saga_state.sql not found"
    exit 1
fi

# Check 7: Verify saga library exists
echo "📋 Check 7: Saga framework library..."
if [ -f "libs/saga/__init__.py" ] && [ -f "libs/saga/state_machine.py" ]; then
    echo -e "${GREEN}✓${NC} Saga framework library found"
else
    echo -e "${RED}✗${NC} Saga framework library not found"
    exit 1
fi

# Check 8: Verify eventbus library exists
echo "📋 Check 8: Event bus library..."
if [ -f "libs/eventbus/consumer.py" ] && [ -f "libs/eventbus/producer.py" ]; then
    echo -e "${GREEN}✓${NC} Event bus library found"
else
    echo -e "${RED}✗${NC} Event bus library not found"
    exit 1
fi

# Check 9: Verify Python syntax
echo "📋 Check 9: Python syntax validation..."
python3 -m py_compile services/sagas/main.py 2>/dev/null && \
python3 -m py_compile services/sagas/worker.py 2>/dev/null && \
python3 -m py_compile services/sagas/contract_signing_saga.py 2>/dev/null && \
python3 -m py_compile services/sagas/deliverable_workflow.py 2>/dev/null
if [ $? -eq 0 ]; then
    echo -e "${GREEN}✓${NC} All Python files have valid syntax"
else
    echo -e "${RED}✗${NC} Python syntax errors detected"
    exit 1
fi

# Check 10: Verify documentation
echo "📋 Check 10: Documentation exists..."
if [ -f "docs/implementation/SAGA_WORKER_DEPLOYMENT.md" ]; then
    echo -e "${GREEN}✓${NC} Deployment documentation found"
else
    echo -e "${YELLOW}⚠${NC} Deployment documentation not found (optional)"
fi

echo ""
echo "=========================================="
echo -e "${GREEN}✅ All checks passed!${NC}"
echo ""
echo "Next steps:"
echo "  1. Run Materialize migration:"
echo "     psql -h materialize -p 6875 -U materialize -f mz/migrations/01_saga_state.sql"
echo ""
echo "  2. Build saga worker image:"
echo "     docker compose build saga-worker"
echo ""
echo "  3. Start saga worker:"
echo "     docker compose up -d saga-worker"
echo ""
echo "  4. Verify logs:"
echo "     docker compose logs -f saga-worker"
echo ""
