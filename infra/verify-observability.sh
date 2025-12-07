#!/bin/bash

# Observability Stack Verification Script
# This script verifies that all observability services are running and healthy

set -e

echo "=================================================="
echo "Stream Lakehouse Observability Stack Verification"
echo "=================================================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to check service health
check_service() {
    local service_name=$1
    local health_url=$2
    local expected_status=$3

    echo -n "Checking $service_name... "

    if curl -sf "$health_url" > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Healthy${NC}"
        return 0
    else
        echo -e "${RED}✗ Unhealthy${NC}"
        return 1
    fi
}

# Function to check if container is running
check_container() {
    local container_name=$1

    if docker ps --format '{{.Names}}' | grep -q "^${container_name}$"; then
        return 0
    else
        return 1
    fi
}

echo "1. Checking Docker Containers"
echo "------------------------------"

containers=("stream-lakehouse-prometheus" "stream-lakehouse-grafana" "stream-lakehouse-loki" "stream-lakehouse-promtail")
all_running=true

for container in "${containers[@]}"; do
    echo -n "  $container: "
    if check_container "$container"; then
        echo -e "${GREEN}Running${NC}"
    else
        echo -e "${RED}Not Running${NC}"
        all_running=false
    fi
done

echo ""

if [ "$all_running" = false ]; then
    echo -e "${YELLOW}Warning: Some containers are not running. Run 'docker compose up -d' to start them.${NC}"
    echo ""
fi

echo "2. Checking Service Health Endpoints"
echo "-------------------------------------"

failed_checks=0

# Check Prometheus
if ! check_service "Prometheus" "http://localhost:9090/-/healthy" "200"; then
    ((failed_checks++))
fi

# Check Grafana
if ! check_service "Grafana" "http://localhost:3001/api/health" "200"; then
    ((failed_checks++))
fi

# Check Loki
if ! check_service "Loki" "http://localhost:3100/ready" "200"; then
    ((failed_checks++))
fi

# Check Promtail
if ! check_service "Promtail" "http://localhost:9080/ready" "200"; then
    ((failed_checks++))
fi

echo ""

echo "3. Checking Prometheus Targets"
echo "-------------------------------"

if curl -sf http://localhost:9090/api/v1/targets 2>&1 | jq -r '.data.activeTargets[] | "\(.labels.job): \(.health)"' 2>/dev/null; then
    echo -e "${GREEN}✓ Prometheus targets accessible${NC}"
else
    echo -e "${YELLOW}⚠ Could not retrieve Prometheus targets (may need to wait for services to start)${NC}"
fi

echo ""

echo "4. Checking Grafana Datasources"
echo "--------------------------------"

echo -n "  Testing Prometheus datasource... "
if curl -sf -u admin:admin http://localhost:3001/api/datasources/name/Prometheus > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Configured${NC}"
else
    echo -e "${YELLOW}⚠ Not configured yet${NC}"
fi

echo -n "  Testing Loki datasource... "
if curl -sf -u admin:admin http://localhost:3001/api/datasources/name/Loki > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Configured${NC}"
else
    echo -e "${YELLOW}⚠ Not configured yet${NC}"
fi

echo ""

echo "5. Checking Volume Mounts"
echo "-------------------------"

volumes=("stream-lakehouse-prometheus-data" "stream-lakehouse-grafana-data" "stream-lakehouse-loki-data" "stream-lakehouse-promtail-positions")

for volume in "${volumes[@]}"; do
    echo -n "  $volume: "
    if docker volume ls | grep -q "$volume"; then
        echo -e "${GREEN}✓ Exists${NC}"
    else
        echo -e "${RED}✗ Missing${NC}"
    fi
done

echo ""

echo "6. Configuration Files"
echo "----------------------"

configs=(
    "infra/prometheus/prometheus.yml"
    "infra/grafana/datasources/datasources.yml"
    "infra/grafana/dashboards/dashboard.yml"
    "infra/loki/loki-config.yml"
    "infra/loki/promtail-config.yml"
)

for config in "${configs[@]}"; do
    echo -n "  $config: "
    if [ -f "$config" ]; then
        echo -e "${GREEN}✓ Exists${NC}"
    else
        echo -e "${RED}✗ Missing${NC}"
    fi
done

echo ""
echo "=================================================="
echo "Verification Summary"
echo "=================================================="

if [ $failed_checks -eq 0 ] && [ "$all_running" = true ]; then
    echo -e "${GREEN}✓ All observability services are healthy!${NC}"
    echo ""
    echo "Access the services:"
    echo "  • Grafana:    http://localhost:3001 (admin/admin)"
    echo "  • Prometheus: http://localhost:9090"
    echo "  • Loki:       http://localhost:3100 (use via Grafana)"
    echo ""
    echo "Next steps:"
    echo "  1. Open Grafana and explore metrics/logs"
    echo "  2. Create custom dashboards"
    echo "  3. Set up alerts"
else
    echo -e "${YELLOW}⚠ Some services are not healthy or not running${NC}"
    echo ""
    echo "Troubleshooting steps:"
    echo "  1. Check logs: docker compose logs <service-name>"
    echo "  2. Restart services: docker compose restart"
    echo "  3. View service status: docker compose ps"
    echo "  4. Check configurations in infra/ directory"
fi

echo ""
