-- Project Health Materialized View
--
-- Real-time project health dashboard with deliverable tracking and status indicators.

DROP MATERIALIZED VIEW IF EXISTS mv_project_health CASCADE;

CREATE MATERIALIZED VIEW mv_project_health AS
WITH deliverable_metrics AS (
    -- Calculate deliverable metrics per project
    SELECT
        ds.project_id,
        COUNT(*) AS total_deliverables,
        COUNT(da.deliverable_id) AS approved_deliverables,
        MAX(ds.submitted_at) AS last_submission_date,
        MAX(da.approved_at) AS last_approval_date
    FROM v_deliverables_submitted ds
    LEFT JOIN v_deliverables_approved da ON ds.deliverable_id = da.deliverable_id
    GROUP BY ds.project_id
),
project_progress AS (
    -- Calculate project completion percentage
    SELECT
        project_id,
        total_deliverables,
        approved_deliverables,
        CASE
            WHEN total_deliverables > 0
            THEN CAST(100.0 * approved_deliverables / total_deliverables AS NUMERIC(5,2))
            ELSE 0
        END AS completion_pct,
        last_submission_date,
        last_approval_date
    FROM deliverable_metrics
)
SELECT
    p.project_id,
    p.name AS project_name,
    p.client_id,
    p.account_id,
    p.start_date,
    p.end_date,
    p.started_at,
    -- Deliverable metrics
    COALESCE(pp.total_deliverables, 0) AS total_deliverables,
    COALESCE(pp.approved_deliverables, 0) AS approved_deliverables,
    COALESCE(pp.completion_pct, 0) AS completion_pct,
    pp.last_submission_date,
    pp.last_approval_date,
    -- Timeline metrics
    EXTRACT(DAY FROM NOW() - p.started_at) AS days_active,
    EXTRACT(DAY FROM p.end_date - NOW()) AS days_remaining,
    CASE
        WHEN p.end_date < CURRENT_DATE THEN 'Overdue'
        WHEN p.end_date - CURRENT_DATE <= 7 THEN 'Due Soon'
        ELSE 'On Track'
    END AS timeline_status,
    -- Health status calculation
    CASE
        WHEN p.end_date < CURRENT_DATE AND COALESCE(pp.completion_pct, 0) < 100 THEN 'Red'
        WHEN p.end_date - CURRENT_DATE <= 7 AND COALESCE(pp.completion_pct, 0) < 80 THEN 'Yellow'
        WHEN COALESCE(pp.completion_pct, 0) < 50 AND EXTRACT(DAY FROM NOW() - p.started_at) > 30 THEN 'Yellow'
        ELSE 'Green'
    END AS health_status,
    -- Activity indicators
    CASE
        WHEN pp.last_submission_date >= CURRENT_DATE - INTERVAL '7 days' THEN true
        ELSE false
    END AS recent_activity
FROM v_projects_started p
LEFT JOIN project_progress pp ON p.project_id = pp.project_id
ORDER BY p.started_at DESC;

-- Create indexes
CREATE INDEX idx_project_health_client ON mv_project_health(client_id);
CREATE INDEX idx_project_health_account ON mv_project_health(account_id);
CREATE INDEX idx_project_health_status ON mv_project_health(health_status);
CREATE INDEX idx_project_health_started ON mv_project_health(started_at DESC);
