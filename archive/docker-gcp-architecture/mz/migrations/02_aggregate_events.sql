-- Aggregate Events View
--
-- Creates a unified view of all events across all topics for event sourcing.
-- This enables durable aggregate reconstruction from Kafka via Materialize.

-- Drop existing view if it exists
DROP VIEW IF EXISTS v_aggregate_events CASCADE;

-- Create unified aggregate events view
-- This view combines events from all topics and provides them in chronological order
CREATE VIEW v_aggregate_events AS
-- Account events from crm.accounts
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'crm.accounts' AS topic,
    event AS full_event
FROM v_account_events

UNION ALL

-- Opportunity events from crm.opportunities
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'crm.opportunities' AS topic,
    event AS full_event
FROM v_opportunity_events

UNION ALL

-- Proposal events from sales.proposals
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'sales.proposals' AS topic,
    event AS full_event
FROM v_proposal_events

UNION ALL

-- Project events from pm.projects
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'pm.projects' AS topic,
    event AS full_event
FROM v_project_events

UNION ALL

-- Deliverable events from pm.deliverables
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'pm.deliverables' AS topic,
    event AS full_event
FROM v_deliverable_events

UNION ALL

-- Invoice events from finance.invoices
SELECT
    event->>'event_id' AS event_id,
    event->>'type' AS event_type,
    event->'aggregate'->>'type' AS aggregate_type,
    event->'aggregate'->>'id' AS aggregate_id,
    CAST(event->'aggregate'->>'version' AS INTEGER) AS version,
    event->'data' AS data,
    event->'meta' AS meta,
    event->'actor' AS actor,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS occurred_at,
    event->>'correlation_id' AS correlation_id,
    'finance.invoices' AS topic,
    event AS full_event
FROM v_invoice_events;

-- Create index on aggregate_id for fast lookups
CREATE INDEX idx_aggregate_events_aggregate_id ON v_aggregate_events (aggregate_id);

-- Create index on aggregate_type for filtering
CREATE INDEX idx_aggregate_events_type ON v_aggregate_events (aggregate_type);

-- Create materialized view for latest aggregate versions (snapshot optimization)
CREATE MATERIALIZED VIEW mv_aggregate_snapshots AS
SELECT
    aggregate_id,
    aggregate_type,
    MAX(version) AS latest_version,
    MAX(occurred_at) AS last_event_at,
    COUNT(*) AS event_count
FROM v_aggregate_events
GROUP BY aggregate_id, aggregate_type;

-- Create index on aggregate_id for snapshot lookups
CREATE INDEX idx_snapshots_aggregate_id ON mv_aggregate_snapshots (aggregate_id);
