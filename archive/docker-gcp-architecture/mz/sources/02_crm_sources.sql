-- CRM Event Sources
--
-- Creates Materialize sources from Kafka topics for CRM events.
-- Events are stored as JSONB for flexible querying.

-- Drop existing sources if they exist
DROP SOURCE IF EXISTS src_crm_accounts CASCADE;
DROP SOURCE IF EXISTS src_crm_opportunities CASCADE;

-- Account events source
CREATE SOURCE src_crm_accounts
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'crm.accounts'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse account events as JSON
CREATE VIEW v_account_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_crm_accounts
) AS decoded_accounts;

-- Opportunity events source
CREATE SOURCE src_crm_opportunities
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'crm.opportunities'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse opportunity events as JSON
CREATE VIEW v_opportunity_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_crm_opportunities
) AS decoded_opportunities;

-- Extract account created events
CREATE VIEW v_accounts_created AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS account_id,
    (event->'data'->>'name') AS name,
    (event->'data'->>'industry') AS industry,
    (event->'data'->>'website') AS website,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS created_at,
    (event->'actor'->>'user_id') AS created_by
FROM v_account_events
WHERE event->>'type' = 'AccountCreated';

-- Extract opportunity created events
CREATE VIEW v_opportunities_created AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS opportunity_id,
    (event->'data'->>'account_id') AS account_id,
    (event->'data'->>'name') AS name,
    CAST(event->'data'->>'amount' AS NUMERIC) AS amount,
    (event->'data'->>'stage') AS stage,
    CAST(event->'data'->>'probability' AS INTEGER) AS probability,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS created_at
FROM v_opportunity_events
WHERE event->>'type' = 'OpportunityCreated';

-- Extract stage change events
CREATE VIEW v_opportunity_stage_changes AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS opportunity_id,
    (event->'data'->>'new_stage') AS new_stage,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS changed_at
FROM v_opportunity_events
WHERE event->>'type' = 'StageChanged';
