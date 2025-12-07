-- Materialize Bootstrap SQL
-- This script sets up the Materialize streaming SQL infrastructure
-- Creates: Kafka connection, sources, views, and materialized views
--
-- Pattern: Event Sourcing + CQRS
-- - Raw events from Redpanda (source of truth)
-- - Parsed views (transformations)
-- - Materialized views (optimized read models)

-- ============================================================================
-- Step 1: Create Kafka Connection to Redpanda
-- ============================================================================

-- Drop existing connection if it exists (for idempotency)
DROP CONNECTION IF EXISTS kafka_conn CASCADE;

-- Create connection to Redpanda broker
-- Uses internal Docker network hostname
CREATE CONNECTION kafka_conn
  TO KAFKA (BROKER 'redpanda:9092');

\echo 'Kafka connection created'

-- ============================================================================
-- Step 2: Create Raw Source from Items Topic
-- ============================================================================

-- Drop existing source if it exists
DROP SOURCE IF EXISTS items_raw CASCADE;

-- Create source that reads raw bytes from the 'items' topic
-- FORMAT BYTES means we'll parse JSON ourselves in views
-- ENVELOPE NONE means we expect regular messages (not change data capture)
CREATE SOURCE items_raw
  FROM KAFKA CONNECTION kafka_conn (TOPIC 'items')
  FORMAT BYTES
  ENVELOPE NONE;

\echo 'Raw source created'

-- ============================================================================
-- Step 3: Parse JSON Events into Structured View
-- ============================================================================

-- Drop existing view if it exists
DROP VIEW IF EXISTS items_parsed CASCADE;

-- Parse raw bytes into structured columns
-- This view extracts all fields from the JSON event structure
CREATE VIEW items_parsed AS
SELECT
  (j->>'event_type')::text           AS event_type,
  (j->>'id')::text                   AS id,
  (j->>'parent_id')::text            AS parent_id,
  (j->>'path')::text                 AS path,
  (j->>'kind')::text                 AS kind,
  (j->'metadata')                    AS metadata,
  (j->'data')                        AS payload,
  COALESCE((j->>'version')::int, 1)  AS version,
  (j->>'ts')::timestamp              AS ts
FROM (
  SELECT (convert_from(items_raw.data, 'utf8')::jsonb) AS j
  FROM items_raw
) s;

\echo 'Parsed view created'

-- ============================================================================
-- Step 4: Create Latest Items Materialized View (CQRS Read Model)
-- ============================================================================

-- Drop existing materialized view if it exists
DROP MATERIALIZED VIEW IF EXISTS items_latest;

-- Create materialized view showing only the latest version of each item
-- This implements the "read model" in CQRS pattern
-- Uses a CTE (Common Table Expression) to find max version per item
CREATE MATERIALIZED VIEW items_latest AS
WITH ranked AS (
  SELECT
    id,
    MAX(version) AS max_version
  FROM items_parsed
  WHERE event_type IN ('ItemCreated', 'ItemUpdated')
  GROUP BY id
)
SELECT
  p.event_type,
  p.id,
  p.parent_id,
  p.path,
  p.kind,
  p.metadata,
  p.payload,
  p.version,
  p.ts
FROM items_parsed p
INNER JOIN ranked r
  ON p.id = r.id
  AND p.version = r.max_version
WHERE p.event_type IN ('ItemCreated', 'ItemUpdated');

\echo 'items_latest materialized view created'

-- ============================================================================
-- Step 5: Create Pages Materialized View (Domain Projection)
-- ============================================================================

-- Drop existing materialized view if it exists
DROP MATERIALIZED VIEW IF EXISTS pages;

-- Create domain-specific view for pages
-- Extracts and flattens page-specific fields from metadata and payload
-- This is a "projection" of items filtered by kind='page'
CREATE MATERIALIZED VIEW pages AS
SELECT
  id,
  parent_id,
  path,
  kind,
  metadata->>'title'                 AS title,
  metadata->>'lang'                  AS lang,
  COALESCE(
    payload->>'body',
    payload->>'text',
    payload->>'content'
  )                                  AS body_html,
  version,
  ts
FROM items_latest
WHERE kind = 'page';

\echo 'pages materialized view created'

-- ============================================================================
-- Step 6: Create Item Paths Utility View
-- ============================================================================

-- Drop existing materialized view if it exists
DROP MATERIALIZED VIEW IF EXISTS item_paths;

-- Create utility view for path analysis
-- Splits paths into segments for hierarchical queries
CREATE MATERIALIZED VIEW item_paths AS
SELECT
  id,
  path,
  regexp_split_to_array(path, '/') AS segments,
  array_length(regexp_split_to_array(path, '/'), 1) AS depth
FROM items_latest;

\echo 'item_paths materialized view created'

-- ============================================================================
-- Step 7: Create Additional Domain Views (Optional)
-- ============================================================================

-- Folders View
DROP MATERIALIZED VIEW IF EXISTS folders;

CREATE MATERIALIZED VIEW folders AS
SELECT
  id,
  parent_id,
  path,
  metadata->>'title'                 AS title,
  version,
  ts
FROM items_latest
WHERE kind = 'folder';

\echo 'folders materialized view created'

-- ============================================================================
-- Step 8: Create Indexes for Performance (Optional but Recommended)
-- ============================================================================

-- Note: Materialize automatically maintains indexes for materialized views
-- These are implicit and don't need to be created explicitly
-- However, you can create indexes on specific access patterns if needed

-- Example: Index on path for prefix queries (commented out - Materialize handles this)
-- CREATE INDEX idx_items_path ON items_latest(path);

-- ============================================================================
-- Step 9: Verification Queries
-- ============================================================================

-- Count items by kind
\echo 'Verification: Counting items by kind'
SELECT
  kind,
  COUNT(*) as count
FROM items_latest
GROUP BY kind
ORDER BY count DESC;

-- Show recent events
\echo 'Verification: Recent events'
SELECT
  event_type,
  id,
  kind,
  path,
  ts
FROM items_parsed
ORDER BY ts DESC
LIMIT 10;

-- ============================================================================
-- Bootstrap Complete
-- ============================================================================

\echo ''
\echo '========================================='
\echo 'Materialize Bootstrap Complete!'
\echo '========================================='
\echo ''
\echo 'Available Views:'
\echo '  - items_parsed        : Parsed JSON events'
\echo '  - items_latest        : Latest version of each item'
\echo '  - pages               : Pages with title, lang, body'
\echo '  - folders             : Folders hierarchy'
\echo '  - item_paths          : Path segments and depth'
\echo ''
\echo 'Test Queries:'
\echo '  SELECT COUNT(*) FROM items_latest;'
\echo '  SELECT * FROM pages LIMIT 5;'
\echo '  SELECT * FROM item_paths WHERE depth = 3;'
\echo ''
\echo 'Next Steps:'
\echo '  1. Run: make seed      # Send sample events'
\echo '  2. Run: make test-api  # Test API endpoints'
\echo '  3. Run: make test-rag  # Test RAG queries'
\echo ''
