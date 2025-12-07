-- Finance Event Sources
--
-- Creates Materialize sources from Kafka topics for Finance events.

-- Drop existing sources
DROP SOURCE IF EXISTS src_finance_invoices CASCADE;
DROP SOURCE IF EXISTS src_finance_payments CASCADE;

-- Invoice events source
CREATE SOURCE src_finance_invoices
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'finance.invoices'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse invoice events as JSON
CREATE VIEW v_invoice_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_finance_invoices
) AS decoded_invoices;

-- Extract invoice issued events
CREATE VIEW v_invoices_issued AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS invoice_id,
    (event->'data'->>'project_id') AS project_id,
    (event->'data'->>'invoice_type') AS invoice_type,
    CAST(event->'data'->>'amount' AS NUMERIC) AS amount,
    CAST(event->'data'->>'due_date' AS DATE) AS due_date,
    CAST(event->'data'->>'issued_at' AS TIMESTAMP) AS issued_at,
    (event->'meta'->>'client_id') AS client_id,
    (event->'meta'->>'account_id') AS account_id
FROM v_invoice_events
WHERE event->>'type' = 'InvoiceIssued';

-- Payment events source
CREATE SOURCE src_finance_payments
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'finance.payments'
)
FORMAT BYTES
ENVELOPE NONE;

-- Parse payment events as JSON
CREATE VIEW v_payment_events AS
SELECT
    raw_data,
    raw_data::jsonb AS event
FROM (
    SELECT CONVERT_FROM(data, 'utf8') AS raw_data
    FROM src_finance_payments
) AS decoded_payments;

-- Extract payment received events
CREATE VIEW v_payments_received AS
SELECT
    event->>'event_id' AS event_id,
    (event->'aggregate'->>'id') AS invoice_id,
    (event->'data'->>'payment_id') AS payment_id,
    CAST(event->'data'->>'amount' AS NUMERIC) AS amount,
    (event->'data'->>'payment_method') AS payment_method,
    CAST(event->'data'->>'received_at' AS TIMESTAMP) AS received_at
FROM v_payment_events
WHERE event->>'type' = 'PaymentReceived';
