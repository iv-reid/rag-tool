-- Client Portal Materialized View
-- Provides project, deliverable, and invoice summaries for client portal pages.

DROP MATERIALIZED VIEW IF EXISTS mv_client_portal CASCADE;

CREATE MATERIALIZED VIEW mv_client_portal AS
WITH recent_deliverables AS (
    SELECT
        ds.project_id,
        ds.deliverable_id,
        ds.title,
        ds.artifact_uri,
        ds.submitted_at,
        da.approved_at,
        CASE
            WHEN da.approved_at IS NOT NULL THEN 'Approved'
            ELSE 'Pending Review'
        END AS deliverable_status,
        ROW_NUMBER() OVER (
            PARTITION BY ds.project_id
            ORDER BY ds.submitted_at DESC
        ) AS rn
    FROM v_deliverables_submitted ds
    LEFT JOIN v_deliverables_approved da ON ds.deliverable_id = da.deliverable_id
),
project_deliverables AS (
    SELECT
        project_id,
        COUNT(*) AS total_deliverables,
        COUNT(approved_at) AS approved_deliverables,
        jsonb_agg(
            jsonb_build_object(
                'deliverable_id', deliverable_id,
                'title', title,
                'status', deliverable_status,
                'submitted_at', submitted_at,
                'approved_at', approved_at,
                'artifact_uri', artifact_uri
            )
            ORDER BY submitted_at DESC
        ) FILTER (WHERE rn <= 5) AS recent_deliverables
    FROM recent_deliverables
    GROUP BY project_id
),
payments AS (
    SELECT invoice_id, SUM(amount) AS amount
    FROM v_payments_received
    GROUP BY invoice_id
),
invoice_rows AS (
    SELECT
        i.project_id,
        i.invoice_id,
        i.invoice_number,
        i.amount,
        i.due_date,
        i.issued_at,
        COALESCE(p.amount, 0) AS paid_amount,
        CASE
            WHEN COALESCE(p.amount, 0) >= i.amount THEN 'paid'
            WHEN i.due_date < CURRENT_DATE THEN 'overdue'
            ELSE 'unpaid'
        END AS status,
        ROW_NUMBER() OVER (
            PARTITION BY i.project_id
            ORDER BY i.issued_at DESC
        ) AS rn
    FROM v_invoices_issued i
    LEFT JOIN payments p ON i.invoice_id = p.invoice_id
),
project_invoices AS (
    SELECT
        project_id,
        COUNT(*) AS total_invoices,
        COUNT(*) FILTER (WHERE status = 'paid') AS paid_invoices,
        SUM(amount) AS total_invoiced,
        SUM(paid_amount) AS total_paid,
        jsonb_agg(
            jsonb_build_object(
                'invoice_id', invoice_id,
                'invoice_number', invoice_number,
                'total', amount,
                'amount_due', amount - paid_amount,
                'status', status,
                'due_date', due_date,
                'issued_at', issued_at
            )
            ORDER BY issued_at DESC
        ) FILTER (WHERE rn <= 10) AS recent_invoices
    FROM invoice_rows
    GROUP BY project_id
),
project_base AS (
    SELECT
        ph.project_id,
        ph.project_name,
        ph.account_id,
        ph.client_id,
        ph.start_date,
        ph.end_date,
        ph.started_at,
        ph.health_status,
        ph.completion_pct,
        COALESCE(ph.last_submission_date, ph.last_approval_date, ph.started_at) AS last_update_at,
        ph.total_deliverables,
        ph.approved_deliverables,
        ph.timeline_status
    FROM mv_project_health ph
)
SELECT
    pb.client_id,
    pb.account_id,
    pb.project_id,
    pb.project_name,
    pb.timeline_status AS status,
    pb.health_status,
    COALESCE(pb.completion_pct, 0)::DOUBLE PRECISION AS completion_percentage,
    pb.start_date::text AS start_date,
    pb.end_date::text AS planned_end_date,
    pb.last_update_at::text AS last_update_at,
    COALESCE(pd.total_deliverables, 0) AS deliverables_total,
    COALESCE(pd.approved_deliverables, 0) AS deliverables_approved,
    COALESCE(pi.total_invoices, 0) AS invoices_total,
    COALESCE(pi.paid_invoices, 0) AS invoices_paid,
    COALESCE(pd.recent_deliverables, '[]'::jsonb) AS recent_deliverables,
    COALESCE(pi.recent_invoices, '[]'::jsonb) AS recent_invoices,
    COALESCE(pi.total_invoiced, 0) AS total_invoiced,
    COALESCE(pi.total_paid, 0) AS total_paid
FROM project_base pb
LEFT JOIN project_deliverables pd ON pb.project_id = pd.project_id
LEFT JOIN project_invoices pi ON pb.project_id = pi.project_id
ORDER BY pb.started_at DESC;

CREATE INDEX idx_client_portal_client ON mv_client_portal(client_id);
CREATE INDEX idx_client_portal_account ON mv_client_portal(account_id);
CREATE INDEX idx_client_portal_status ON mv_client_portal(status);
CREATE INDEX idx_client_portal_started ON mv_client_portal(start_date DESC);
