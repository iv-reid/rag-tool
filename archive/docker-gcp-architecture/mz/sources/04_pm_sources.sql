-- Project Management Event Sources
--
-- Creates Materialize sources from Kafka topics for PM events.

-- Drop existing sources
DROP SOURCE IF EXISTS src_pm_projects CASCADE;
DROP SOURCE IF EXISTS src_pm_deliverables CASCADE;

-- Project events source
CREATE SOURCE src_pm_projects
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'pm.projects'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse project events as JSON
CREATE VIEW v_project_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_pm_projects
) AS decoded_projects;

-- Extract project started events
CREATE VIEW v_projects_started AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS project_id,
    (event->'data'->>'opportunity_id') AS opportunity_id,
    (event->'data'->>'name') AS name,
    CAST(event->'data'->>'start_date' AS DATE) AS start_date,
    CAST(event->'data'->>'end_date' AS DATE) AS end_date,
    (event->'meta'->>'client_id') AS client_id,
    (event->'meta'->>'account_id') AS account_id,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS started_at
FROM v_project_events
WHERE event->>'type' = 'ProjectStarted';

-- Deliverable events source
CREATE SOURCE src_pm_deliverables
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'pm.deliverables'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse deliverable events as JSON
CREATE VIEW v_deliverable_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_pm_deliverables
) AS decoded_deliverables;

-- Extract deliverable submitted events
CREATE VIEW v_deliverables_submitted AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS deliverable_id,
    (event->'data'->>'project_id') AS project_id,
    (event->'data'->>'milestone_id') AS milestone_id,
    (event->'data'->>'title') AS title,
    (event->'data'->>'artifact_uri') AS artifact_uri,
    CAST(event->'data'->>'submitted_at' AS TIMESTAMP) AS submitted_at,
    (event->'meta'->>'client_id') AS client_id
FROM v_deliverable_events
WHERE event->>'type' = 'DeliverableSubmitted';

-- Extract deliverable approved events
CREATE VIEW v_deliverables_approved AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS deliverable_id,
    (event->'data'->>'comment') AS comment,
    CAST(event->'data'->>'approved_at' AS TIMESTAMP) AS approved_at,
    (event->'actor'->>'user_id') AS approved_by
FROM v_deliverable_events
WHERE event->>'type' = 'DeliverableApproved';
