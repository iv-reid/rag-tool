-- Aggregate Latest State Views
--
-- Creates materialized views showing the latest state of each aggregate.
-- These views are useful for:
-- - Query API (current state lookups)
-- - Authorization checks (ACL verification)
-- - Dashboard displays
-- - Aggregate existence checks

-- =============================================================================
-- ACCOUNTS - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_accounts_latest CASCADE;

CREATE MATERIALIZED VIEW mv_accounts_latest AS
SELECT
    ac.account_id,
    ac.name,
    ac.industry,
    ac.website,
    ac.created_at,
    ac.created_by,
    -- Get contact info from latest contact updated event if available
    NULL::TEXT AS contact_email,
    NULL::TEXT AS contact_phone,
    -- Metadata
    (SELECT COUNT(*) FROM v_account_events WHERE (event->'aggregate'->>'id') = ac.account_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_account_events
     WHERE (event->'aggregate'->>'id') = ac.account_id) AS current_version
FROM v_accounts_created ac;

CREATE INDEX idx_accounts_latest_id ON mv_accounts_latest(account_id);
CREATE INDEX idx_accounts_latest_name ON mv_accounts_latest(name);

-- =============================================================================
-- OPPORTUNITIES - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_opportunities_latest CASCADE;

CREATE MATERIALIZED VIEW mv_opportunities_latest AS
WITH latest_stages AS (
    SELECT DISTINCT ON (opportunity_id)
        opportunity_id,
        new_stage AS current_stage
    FROM v_opportunity_stage_changes
    ORDER BY opportunity_id, changed_at DESC
)
SELECT
    o.opportunity_id,
    o.account_id,
    o.name,
    o.amount,
    COALESCE(ls.current_stage, o.stage) AS stage,
    o.probability,
    o.created_at,
    -- Metadata
    (SELECT COUNT(*) FROM v_opportunity_events WHERE (event->'aggregate'->>'id') = o.opportunity_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_opportunity_events
     WHERE (event->'aggregate'->>'id') = o.opportunity_id) AS current_version
FROM v_opportunities_created o
LEFT JOIN latest_stages ls ON o.opportunity_id = ls.opportunity_id;

CREATE INDEX idx_opportunities_latest_id ON mv_opportunities_latest(opportunity_id);
CREATE INDEX idx_opportunities_latest_account ON mv_opportunities_latest(account_id);
CREATE INDEX idx_opportunities_latest_stage ON mv_opportunities_latest(stage);

-- =============================================================================
-- PROPOSALS - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_proposals_latest CASCADE;

CREATE MATERIALIZED VIEW mv_proposals_latest AS
SELECT
    pd.proposal_id,
    pd.opportunity_id,
    pd.title,
    pd.content,
    pd.subtotal,
    pd.tax,
    pd.total,
    pd.drafted_at,
    ps.recipient_email AS shared_with,
    ps.shared_at,
    psg.signer_name,
    psg.signed_at,
    -- Status derived from events
    CASE
        WHEN psg.signed_at IS NOT NULL THEN 'signed'
        WHEN ps.shared_at IS NOT NULL THEN 'shared'
        ELSE 'draft'
    END AS status,
    -- Metadata
    (SELECT COUNT(*) FROM v_proposal_events WHERE (event->'aggregate'->>'id') = pd.proposal_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_proposal_events
     WHERE (event->'aggregate'->>'id') = pd.proposal_id) AS current_version
FROM v_proposals_drafted pd
LEFT JOIN v_proposals_shared ps ON pd.proposal_id = ps.proposal_id
LEFT JOIN v_proposals_signed psg ON pd.proposal_id = psg.proposal_id;

CREATE INDEX idx_proposals_latest_id ON mv_proposals_latest(proposal_id);
CREATE INDEX idx_proposals_latest_opportunity ON mv_proposals_latest(opportunity_id);
CREATE INDEX idx_proposals_latest_status ON mv_proposals_latest(status);

-- =============================================================================
-- PROJECTS - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_projects_latest CASCADE;

CREATE MATERIALIZED VIEW mv_projects_latest AS
SELECT
    ps.project_id,
    ps.opportunity_id,
    ps.name,
    ps.client_id,
    ps.account_id,
    ps.start_date,
    ps.end_date,
    ps.started_at,
    -- Calculate project status based on deliverables if available
    'active' AS status,  -- TODO: Update based on project completion events
    -- Deliverable counts
    (SELECT COUNT(*) FROM v_deliverables_submitted ds WHERE ds.project_id = ps.project_id) AS deliverables_submitted,
    (SELECT COUNT(*) FROM v_deliverables_approved da WHERE da.project_id = ps.project_id) AS deliverables_approved,
    -- Metadata
    (SELECT COUNT(*) FROM v_project_events WHERE (event->'aggregate'->>'id') = ps.project_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_project_events
     WHERE (event->'aggregate'->>'id') = ps.project_id) AS current_version
FROM v_projects_started ps;

CREATE INDEX idx_projects_latest_id ON mv_projects_latest(project_id);
CREATE INDEX idx_projects_latest_client ON mv_projects_latest(client_id);
CREATE INDEX idx_projects_latest_account ON mv_projects_latest(account_id);
CREATE INDEX idx_projects_latest_status ON mv_projects_latest(status);

-- =============================================================================
-- DELIVERABLES - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_deliverables_latest CASCADE;

CREATE MATERIALIZED VIEW mv_deliverables_latest AS
SELECT
    ds.deliverable_id,
    ds.project_id,
    ds.milestone_id,
    ds.title,
    ds.artifact_uri,
    ds.submitted_at,
    da.comment AS approval_comment,
    da.approved_at,
    da.approved_by,
    -- Status
    CASE
        WHEN da.approved_at IS NOT NULL THEN 'approved'
        ELSE 'submitted'
    END AS status,
    -- Metadata
    (SELECT COUNT(*) FROM v_deliverable_events WHERE (event->'aggregate'->>'id') = ds.deliverable_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_deliverable_events
     WHERE (event->'aggregate'->>'id') = ds.deliverable_id) AS current_version
FROM v_deliverables_submitted ds
LEFT JOIN v_deliverables_approved da ON ds.deliverable_id = da.deliverable_id;

CREATE INDEX idx_deliverables_latest_id ON mv_deliverables_latest(deliverable_id);
CREATE INDEX idx_deliverables_latest_project ON mv_deliverables_latest(project_id);
CREATE INDEX idx_deliverables_latest_status ON mv_deliverables_latest(status);

-- =============================================================================
-- INVOICES - Latest State
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_invoices_latest CASCADE;

CREATE MATERIALIZED VIEW mv_invoices_latest AS
WITH payment_totals AS (
    SELECT
        invoice_id,
        SUM(CAST(event->'data'->>'amount' AS NUMERIC)) AS total_paid,
        COUNT(*) AS payment_count
    FROM v_invoice_events
    WHERE event->>'type' = 'PaymentRecorded'
    GROUP BY invoice_id
)
SELECT
    ii.invoice_id,
    ii.project_id,
    ii.invoice_type,
    ii.amount,
    ii.due_date,
    ii.issued_at,
    COALESCE(pt.total_paid, 0) AS amount_paid,
    ii.amount - COALESCE(pt.total_paid, 0) AS amount_due,
    COALESCE(pt.payment_count, 0) AS payment_count,
    -- Status
    CASE
        WHEN COALESCE(pt.total_paid, 0) >= ii.amount THEN 'paid'
        WHEN COALESCE(pt.total_paid, 0) > 0 THEN 'partially_paid'
        WHEN ii.due_date < NOW() THEN 'overdue'
        ELSE 'issued'
    END AS status,
    -- Metadata
    (SELECT COUNT(*) FROM v_invoice_events WHERE (event->'aggregate'->>'id') = ii.invoice_id) AS event_count,
    (SELECT MAX(CAST(event->'aggregate'->>'version' AS INTEGER))
     FROM v_invoice_events
     WHERE (event->'aggregate'->>'id') = ii.invoice_id) AS current_version
FROM v_invoices_issued ii
LEFT JOIN payment_totals pt ON ii.invoice_id = pt.invoice_id;

CREATE INDEX idx_invoices_latest_id ON mv_invoices_latest(invoice_id);
CREATE INDEX idx_invoices_latest_project ON mv_invoices_latest(project_id);
CREATE INDEX idx_invoices_latest_status ON mv_invoices_latest(status);
CREATE INDEX idx_invoices_latest_due_date ON mv_invoices_latest(due_date);

-- =============================================================================
-- SUMMARY STATISTICS
-- =============================================================================

DROP MATERIALIZED VIEW IF EXISTS mv_aggregate_stats CASCADE;

CREATE MATERIALIZED VIEW mv_aggregate_stats AS
SELECT
    'accounts' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_accounts_latest

UNION ALL

SELECT
    'opportunities' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_opportunities_latest

UNION ALL

SELECT
    'proposals' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_proposals_latest

UNION ALL

SELECT
    'projects' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_projects_latest

UNION ALL

SELECT
    'deliverables' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_deliverables_latest

UNION ALL

SELECT
    'invoices' AS aggregate_type,
    COUNT(*) AS total_count,
    AVG(event_count) AS avg_events_per_aggregate,
    MAX(current_version) AS max_version
FROM mv_invoices_latest;
