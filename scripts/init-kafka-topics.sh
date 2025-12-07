#!/bin/bash
#
# Initialize Kafka Topics for Agency OS
#
# This script creates all required topics with proper partitioning and replication.
# Run after Redpanda is healthy.

set -e

REDPANDA_CONTAINER="stream-lakehouse-redpanda"

echo "🚀 Initializing Kafka topics for Agency OS..."

# Function to create topic
create_topic() {
    local topic=$1
    local partitions=${2:-3}
    local replicas=${3:-1}

    echo "Creating topic: $topic (partitions=$partitions, replicas=$replicas)"

    docker exec -i $REDPANDA_CONTAINER rpk topic create "$topic" \
        --partitions "$partitions" \
        --replicas "$replicas" \
        --config retention.ms=604800000 \
        --config cleanup.policy=compact \
        2>&1 | grep -v "TOPIC_ALREADY_EXISTS" || true
}

# CRM Topics
echo ""
echo "📊 Creating CRM topics..."
create_topic "crm.accounts" 3 1
create_topic "crm.opportunities" 3 1

# Sales Topics
echo ""
echo "💼 Creating Sales topics..."
create_topic "sales.proposals" 3 1

# Legal Topics
echo ""
echo "⚖️  Creating Legal topics..."
create_topic "legal.contracts" 3 1

# Project Management Topics
echo ""
echo "📋 Creating Project Management topics..."
create_topic "pm.projects" 3 1
create_topic "pm.milestones" 3 1
create_topic "pm.tasks" 3 1
create_topic "pm.deliverables" 3 1

# Finance Topics
echo ""
echo "💰 Creating Finance topics..."
create_topic "finance.invoices" 3 1
create_topic "finance.payments" 3 1

# Marketing Topics
echo ""
echo "📢 Creating Marketing topics..."
create_topic "mkt.case_studies" 3 1

# Dead Letter Queue Topics
echo ""
echo "🔴 Creating DLQ topics..."
create_topic "dlq.crm.accounts" 3 1
create_topic "dlq.crm.opportunities" 3 1
create_topic "dlq.sales.proposals" 3 1
create_topic "dlq.pm.projects" 3 1
create_topic "dlq.pm.deliverables" 3 1
create_topic "dlq.finance.invoices" 3 1

echo ""
echo "✅ All topics created successfully!"
echo ""
echo "📋 Listing all topics:"
docker exec -i $REDPANDA_CONTAINER rpk topic list

echo ""
echo "🎉 Kafka topics initialization complete!"
