#!/bin/bash
#
# Setup Qdrant collections for Agency OS RAG
#
# Creates collections with correct vector dimensions and security metadata
# as specified in v2-ops-execution-plan.md Phase 3.1.2
#

set -e

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Configuration
QDRANT_URL="${QDRANT_URL:-http://localhost:6333}"
VECTOR_SIZE="${VECTOR_SIZE:-384}"  # all-MiniLM-L6-v2 dimension
DISTANCE="${DISTANCE:-Cosine}"
SHARD_NUMBER="${SHARD_NUMBER:-1}"
REPLICATION_FACTOR="${REPLICATION_FACTOR:-1}"

echo -e "${GREEN}=== Qdrant Collection Setup ===${NC}"
echo "Qdrant URL: $QDRANT_URL"
echo "Vector Size: $VECTOR_SIZE"
echo "Distance: $DISTANCE"
echo ""

# Check if Qdrant is accessible
if ! curl -sf "$QDRANT_URL/collections" > /dev/null 2>&1; then
    echo -e "${RED}Error: Qdrant is not accessible at $QDRANT_URL${NC}"
    echo "Start it with: make up"
    exit 1
fi

# Function to create collection
create_collection() {
    local collection_name=$1
    local description=$2

    echo -e "${YELLOW}Creating collection: $collection_name${NC}"
    echo "  Description: $description"

    # Check if collection exists
    if curl -sf "$QDRANT_URL/collections/$collection_name" > /dev/null 2>&1; then
        echo -e "${GREEN}  ✓ Collection '$collection_name' already exists${NC}"
        return 0
    fi

    # Create collection with payload schema
    local payload=$(cat <<EOF
{
  "vectors": {
    "size": $VECTOR_SIZE,
    "distance": "$DISTANCE"
  },
  "shard_number": $SHARD_NUMBER,
  "replication_factor": $REPLICATION_FACTOR,
  "optimizers_config": {
    "default_segment_number": 2,
    "indexing_threshold": 20000
  },
  "hnsw_config": {
    "m": 16,
    "ef_construct": 100,
    "full_scan_threshold": 10000
  },
  "on_disk_payload": false
}
EOF
)

    if curl -sf -X PUT "$QDRANT_URL/collections/$collection_name" \
        -H "Content-Type: application/json" \
        -d "$payload" > /dev/null 2>&1; then
        echo -e "${GREEN}  ✓ Created collection '$collection_name'${NC}"
    else
        echo -e "${RED}  ✗ Failed to create collection '$collection_name'${NC}"
        return 1
    fi

    # Create payload indexes for security metadata
    create_payload_index "$collection_name" "account_id" "keyword"
    create_payload_index "$collection_name" "client_id" "keyword"
    create_payload_index "$collection_name" "project_id" "keyword"
    create_payload_index "$collection_name" "privacy_level" "keyword"
    create_payload_index "$collection_name" "document_type" "keyword"
    create_payload_index "$collection_name" "created_at" "datetime"
}

# Function to create payload index
create_payload_index() {
    local collection_name=$1
    local field_name=$2
    local field_type=$3

    local payload=$(cat <<EOF
{
  "field_name": "$field_name",
  "field_schema": "$field_type"
}
EOF
)

    if curl -sf -X PUT "$QDRANT_URL/collections/$collection_name/index" \
        -H "Content-Type: application/json" \
        -d "$payload" > /dev/null 2>&1; then
        echo -e "${GREEN}    ✓ Created index on '$field_name'${NC}"
    else
        echo -e "${YELLOW}    ! Failed to create index on '$field_name' (may already exist)${NC}"
    fi
}

echo -e "\n${GREEN}--- Document Collections ---${NC}"

create_collection "proposals" \
    "Proposal documents with chunked content"

create_collection "contracts" \
    "Contract documents with terms and conditions"

create_collection "deliverables" \
    "Project deliverable documents and artifacts"

create_collection "case_studies" \
    "Case studies and success stories"

create_collection "status_reports" \
    "Project status reports and updates"

create_collection "meeting_notes" \
    "Meeting notes and action items"

echo -e "\n${GREEN}--- Knowledge Base Collections ---${NC}"

create_collection "documentation" \
    "Internal documentation and guides"

create_collection "policies" \
    "Company policies and procedures"

create_collection "faqs" \
    "Frequently asked questions and answers"

# List all collections
echo -e "\n${GREEN}=== Created Collections ===${NC}"
curl -s "$QDRANT_URL/collections" | python3 -m json.tool | grep '"name"' || echo "Error listing collections"

# Show sample collection info
echo -e "\n${GREEN}=== Sample Collection Configuration ===${NC}"
curl -s "$QDRANT_URL/collections/proposals" | python3 -m json.tool || echo "Error getting collection info"

# Create snapshot (optional)
echo -e "\n${YELLOW}Creating snapshot for backup...${NC}"
SNAPSHOT_DIR="${SNAPSHOT_DIR:-./backups/qdrant}"
mkdir -p "$SNAPSHOT_DIR"

for collection in proposals contracts deliverables case_studies status_reports meeting_notes documentation policies faqs; do
    if curl -sf -X POST "$QDRANT_URL/collections/$collection/snapshots" > /dev/null 2>&1; then
        echo -e "${GREEN}  ✓ Snapshot created for '$collection'${NC}"
    else
        echo -e "${YELLOW}  ! Could not create snapshot for '$collection'${NC}"
    fi
done

echo -e "\n${GREEN}✓ Qdrant collection setup complete!${NC}"
echo ""
echo "Collections created with security metadata schema:"
echo "  • account_id (keyword) - Account ownership"
echo "  • client_id (keyword) - Client identifier"
echo "  • project_id (keyword) - Project association"
echo "  • privacy_level (keyword) - public/internal/confidential/restricted"
echo "  • document_type (keyword) - proposal/contract/deliverable/etc."
echo "  • created_at (datetime) - Document creation timestamp"
echo ""
echo "Next steps:"
echo "  1. Run embedder to populate collections: make embedder-up"
echo "  2. Test RAG queries: curl http://localhost:9000/ask"
echo "  3. View collections: open $QDRANT_URL/dashboard"
