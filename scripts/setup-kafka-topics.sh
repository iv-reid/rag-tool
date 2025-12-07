#!/bin/bash
#
# Setup Kafka topics for Agency OS
#
# Creates topics with correct partitioning, replication, and retention policies
# as specified in v2-ops-execution-plan.md Phase 1.2
#

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
KAFKA_CONTAINER="${KAFKA_CONTAINER:-stream-lakehouse-redpanda}"
PARTITIONS="${PARTITIONS:-3}"
REPLICATION_FACTOR="${REPLICATION_FACTOR:-1}"  # 1 for dev, 3 for prod
RETENTION_MS="${RETENTION_MS:-604800000}"  # 7 days in milliseconds
SEGMENT_MS="${SEGMENT_MS:-86400000}"  # 1 day segments

echo -e "${GREEN}=== Kafka Topic Setup ===${NC}"
echo "Container: $KAFKA_CONTAINER"
echo "Partitions: $PARTITIONS"
echo "Replication Factor: $REPLICATION_FACTOR"
echo "Retention: $RETENTION_MS ms (7 days)"
echo ""

# Check if Redpanda container is running
if ! docker ps | grep -q "$KAFKA_CONTAINER"; then
    echo -e "${RED}Error: Redpanda container '$KAFKA_CONTAINER' is not running${NC}"
    echo "Start it with: make up"
    exit 1
fi

# Function to create topic
create_topic() {
    local topic=$1
    local partitions=${2:-$PARTITIONS}
    local config=${3:-""}

    echo -e "${YELLOW}Creating topic: $topic${NC}"

    # Check if topic exists
    if docker exec "$KAFKA_CONTAINER" rpk topic list | grep -q "^$topic$"; then
        echo -e "${GREEN}  ✓ Topic '$topic' already exists${NC}"
        return 0
    fi

    # Create topic command
    local cmd="docker exec $KAFKA_CONTAINER rpk topic create $topic \
        --partitions $partitions \
        --replicas $REPLICATION_FACTOR \
        --topic-config retention.ms=$RETENTION_MS \
        --topic-config segment.ms=$SEGMENT_MS \
        --topic-config cleanup.policy=delete"

    # Add additional config if provided
    if [ -n "$config" ]; then
        cmd="$cmd $config"
    fi

    # Execute
    if eval "$cmd"; then
        echo -e "${GREEN}  ✓ Created topic '$topic'${NC}"
    else
        echo -e "${RED}  ✗ Failed to create topic '$topic'${NC}"
        return 1
    fi
}

# Function to create compacted topic (for snapshots/latest state)
create_compacted_topic() {
    local topic=$1
    local partitions=${2:-$PARTITIONS}

    echo -e "${YELLOW}Creating compacted topic: $topic${NC}"

    if docker exec "$KAFKA_CONTAINER" rpk topic list | grep -q "^$topic$"; then
        echo -e "${GREEN}  ✓ Topic '$topic' already exists${NC}"
        return 0
    fi

    docker exec "$KAFKA_CONTAINER" rpk topic create "$topic" \
        --partitions "$partitions" \
        --replicas "$REPLICATION_FACTOR" \
        --topic-config retention.ms=$RETENTION_MS \
        --topic-config segment.ms=$SEGMENT_MS \
        --topic-config cleanup.policy=compact \
        --topic-config min.compaction.lag.ms=0 \
        --topic-config delete.retention.ms=86400000

    echo -e "${GREEN}  ✓ Created compacted topic '$topic'${NC}"
}

# Function to create DLQ topic
create_dlq_topic() {
    local source_topic=$1
    local dlq_topic="dlq.$source_topic"

    echo -e "${YELLOW}Creating DLQ: $dlq_topic${NC}"

    if docker exec "$KAFKA_CONTAINER" rpk topic list | grep -q "^$dlq_topic$"; then
        echo -e "${GREEN}  ✓ DLQ '$dlq_topic' already exists${NC}"
        return 0
    fi

    # DLQs use single partition and longer retention
    docker exec "$KAFKA_CONTAINER" rpk topic create "$dlq_topic" \
        --partitions 1 \
        --replicas "$REPLICATION_FACTOR" \
        --topic-config retention.ms=2592000000 \
        --topic-config cleanup.policy=delete

    echo -e "${GREEN}  ✓ Created DLQ '$dlq_topic'${NC}"
}

echo -e "\n${GREEN}--- CRM Topics ---${NC}"
create_topic "crm.accounts" 3
create_dlq_topic "crm.accounts"

create_topic "crm.opportunities" 5  # Higher volume
create_dlq_topic "crm.opportunities"

echo -e "\n${GREEN}--- Sales Topics ---${NC}"
create_topic "sales.proposals" 3
create_dlq_topic "sales.proposals"

create_topic "sales.contracts" 3
create_dlq_topic "sales.contracts"

echo -e "\n${GREEN}--- Project Management Topics ---${NC}"
create_topic "pm.projects" 5  # Higher volume
create_dlq_topic "pm.projects"

create_topic "pm.milestones" 3
create_dlq_topic "pm.milestones"

create_topic "pm.tasks" 5  # Higher volume
create_dlq_topic "pm.tasks"

create_topic "pm.deliverables" 3
create_dlq_topic "pm.deliverables"

echo -e "\n${GREEN}--- Finance Topics ---${NC}"
create_topic "finance.invoices" 3
create_dlq_topic "finance.invoices"

create_topic "finance.payments" 3
create_dlq_topic "finance.payments"

echo -e "\n${GREEN}--- Notification Topics ---${NC}"
create_topic "notifications.email" 5
create_topic "notifications.slack" 3

echo -e "\n${GREEN}--- Saga Topics ---${NC}"
create_topic "sagas.events" 3
create_compacted_topic "sagas.state" 3

echo -e "\n${GREEN}--- System Topics ---${NC}"
create_topic "system.audit" 3
create_compacted_topic "system.snapshots" 3

# List all topics
echo -e "\n${GREEN}=== Created Topics ===${NC}"
docker exec "$KAFKA_CONTAINER" rpk topic list

# Show topic details for verification
echo -e "\n${GREEN}=== Sample Topic Configuration ===${NC}"
docker exec "$KAFKA_CONTAINER" rpk topic describe crm.accounts

echo -e "\n${GREEN}✓ Kafka topic setup complete!${NC}"
echo ""
echo "Next steps:"
echo "  1. Run Materialize sources: psql -h localhost -p 6875 -U materialize -d materialize -f mz/sources/01_kafka_connection.sql"
echo "  2. Verify topics: make kafka-topics"
echo "  3. Test event publishing: make seed"
