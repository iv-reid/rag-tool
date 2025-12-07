-- Sales Event Sources
--
-- Creates Materialize sources from Kafka topics for Sales events (Proposals).

-- Drop existing sources
DROP SOURCE IF EXISTS src_sales_proposals CASCADE;

-- Proposal events source
CREATE SOURCE src_sales_proposals
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'sales.proposals'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse proposal events as JSON
CREATE VIEW v_proposal_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_sales_proposals
) AS decoded_proposals;

-- Extract proposal drafted events
CREATE VIEW v_proposals_drafted AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS proposal_id,
    (event->'data'->>'opportunity_id') AS opportunity_id,
    (event->'data'->>'title') AS title,
    (event->'data'->>'content') AS content,
    CAST(event->'data'->'pricing'->>'subtotal' AS NUMERIC) AS subtotal,
    CAST(event->'data'->'pricing'->>'tax' AS NUMERIC) AS tax,
    CAST(event->'data'->'pricing'->>'total' AS NUMERIC) AS total,
    CAST(event->>'occurred_at' AS TIMESTAMP) AS drafted_at
FROM v_proposal_events
WHERE event->>'type' = 'ProposalDrafted';

-- Extract proposal shared events
CREATE VIEW v_proposals_shared AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS proposal_id,
    (event->'data'->>'recipient_email') AS recipient_email,
    CAST(event->'data'->>'shared_at' AS TIMESTAMP) AS shared_at
FROM v_proposal_events
WHERE event->>'type' = 'ProposalShared';

-- Extract proposal signed events
CREATE VIEW v_proposals_signed AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS proposal_id,
    (event->'data'->>'signer_name') AS signer_name,
    CAST(event->'data'->>'signed_at' AS TIMESTAMP) AS signed_at
FROM v_proposal_events
WHERE event->>'type' = 'ProposalSigned';
