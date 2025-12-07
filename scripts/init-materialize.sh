#!/bin/bash
#
# Initialize Materialize Sources and Views for Agency OS
#
# This script executes all SQL files to set up Kafka sources and materialized views.
# Run after Materialize and Redpanda are healthy.

set -e

MATERIALIZE_HOST="${MATERIALIZE_HOST:-localhost}"
MATERIALIZE_PORT="${MATERIALIZE_PORT:-6875}"
MATERIALIZE_USER="${MATERIALIZE_USER:-materialize}"
MATERIALIZE_DB="${MATERIALIZE_DB:-materialize}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
MZ_DIR="$REPO_ROOT/mz"

echo "🚀 Initializing Materialize for Agency OS..."
echo "📍 Materialize: $MATERIALIZE_HOST:$MATERIALIZE_PORT"
echo ""

# Function to execute SQL file
execute_sql() {
    local file=$1
    local description=$2

    echo "⚙️  $description"
    echo "   File: $(basename $file)"

    psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" -f "$file" 2>&1 | \
        grep -v "NOTICE" | \
        grep -v "psql" || true

    if [ $? -eq 0 ]; then
        echo "   ✅ Success"
    else
        echo "   ❌ Failed"
        exit 1
    fi
    echo ""
}

# 1. Create Kafka connection
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📡 STEP 1: Creating Kafka Connection"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/sources/01_kafka_connection.sql" "Connecting to Redpanda"

# 2. Create CRM sources
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📊 STEP 2: Creating CRM Event Sources"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/sources/02_crm_sources.sql" "Creating CRM sources (accounts, opportunities)"

# 3. Create Sales sources
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💼 STEP 3: Creating Sales Event Sources"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/sources/03_sales_sources.sql" "Creating Sales sources (proposals)"

# 4. Create PM sources
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📋 STEP 4: Creating PM Event Sources"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/sources/04_pm_sources.sql" "Creating PM sources (projects, deliverables)"

# 5. Create Finance sources
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "💰 STEP 5: Creating Finance Event Sources"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/sources/05_finance_sources.sql" "Creating Finance sources (invoices, payments)"

# 6. Create Pipeline view
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📈 STEP 6: Creating Materialized Views"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
execute_sql "$MZ_DIR/views/01_pipeline_view.sql" "Creating Pipeline view"
execute_sql "$MZ_DIR/views/02_project_health_view.sql" "Creating Project Health view"
execute_sql "$MZ_DIR/views/03_ar_aging_view.sql" "Creating AR Aging view"
execute_sql "$MZ_DIR/views/04_client_portal_view.sql" "Creating Client Portal view"

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ Materialize Initialization Complete!"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "📋 Listing all sources:"
psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" \
    -c "SELECT name, type FROM mz_sources ORDER BY name;" 2>/dev/null

echo ""
echo "📊 Listing all materialized views:"
psql -h "$MATERIALIZE_HOST" -p "$MATERIALIZE_PORT" -U "$MATERIALIZE_USER" -d "$MATERIALIZE_DB" \
    -c "SELECT name FROM mz_materialized_views WHERE name LIKE 'mv_%' ORDER BY name;" 2>/dev/null

echo ""
echo "🎉 Ready to query materialized views!"
echo ""
echo "Example queries:"
echo "  psql -h $MATERIALIZE_HOST -p $MATERIALIZE_PORT -U $MATERIALIZE_USER -d $MATERIALIZE_DB"
echo "  SELECT * FROM mv_pipeline LIMIT 10;"
echo "  SELECT * FROM mv_project_health;"
echo "  SELECT * FROM mv_ar_aging;"
