-- BigQuery Materialized Views for Stream Lakehouse RAG
-- Run this after Terraform provisions the BigQuery dataset
--
-- These views replace the Materialize SQL views from the local deployment
-- Adapted for BigQuery SQL syntax

-- ============================================================================
-- Sales Pipeline View
-- ============================================================================

CREATE OR REPLACE MATERIALIZED VIEW `${PROJECT_ID}.agency_os.mv_pipeline`
PARTITION BY DATE(last_updated)
CLUSTER BY account_id, stage
PARTITION BY DATE(last_updated)
CLUSTER BY account_id, stage
AS
WITH opportunity_events AS (
  SELECT
    JSON_VALUE(data, '$.opportunity_id') as opportunity_id,
    account_id,
    JSON_VALUE(data, '$.stage') as stage,
    CAST(JSON_VALUE(data, '$.estimated_value') AS FLOAT64) as estimated_value,
    occurred_at,
    ROW_NUMBER() OVER (
      PARTITION BY JSON_VALUE(data, '$.opportunity_id')
      ORDER BY occurred_at DESC
    ) as rn
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type IN ('opportunity.created', 'opportunity.stage_changed')
),
latest_opportunities AS (
  SELECT *
  FROM opportunity_events
  WHERE rn = 1
),
account_info AS (
  SELECT
    JSON_VALUE(data, '$.account_id') as account_id,
    JSON_VALUE(data, '$.name') as account_name,
    ROW_NUMBER() OVER (
      PARTITION BY JSON_VALUE(data, '$.account_id')
      ORDER BY occurred_at DESC
    ) as rn
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'account.created'
)
SELECT
  lo.account_id,
  COALESCE(ai.account_name, 'Unknown') as account_name,
  lo.stage,
  COUNT(DISTINCT lo.opportunity_id) as opportunity_count,
  SUM(lo.estimated_value) as total_value,
  -- Weighted value (win probability by stage)
  SUM(
    lo.estimated_value *
    CASE lo.stage
      WHEN 'lead' THEN 0.1
      WHEN 'qualified' THEN 0.25
      WHEN 'proposal' THEN 0.5
      WHEN 'negotiation' THEN 0.75
      WHEN 'closed_won' THEN 1.0
      ELSE 0.0
    END
  ) as weighted_value,
  -- Average days in current stage
  AVG(DATE_DIFF(CURRENT_DATE(), DATE(lo.occurred_at), DAY)) as avg_days_in_stage,
  MAX(lo.occurred_at) as last_updated
FROM latest_opportunities lo
LEFT JOIN account_info ai
  ON lo.account_id = ai.account_id AND ai.rn = 1
GROUP BY lo.account_id, ai.account_name, lo.stage;

-- Enable auto-refresh every 5 minutes
-- Note: Adjust refresh interval based on your needs and cost tolerance
-- ALTER MATERIALIZED VIEW `${PROJECT_ID}.agency_os.mv_pipeline`
-- SET OPTIONS (enable_refresh = true, refresh_interval_minutes = 5);

-- ============================================================================
-- Project Health View
-- ============================================================================

CREATE OR REPLACE MATERIALIZED VIEW `${PROJECT_ID}.agency_os.mv_project_health`
PARTITION BY DATE(last_updated)
CLUSTER BY account_id, status
AS
WITH project_events AS (
  SELECT
    JSON_VALUE(data, '$.project_id') as project_id,
    JSON_VALUE(data, '$.name') as project_name,
    account_id,
    JSON_VALUE(data, '$.status') as status,
    CAST(JSON_VALUE(data, '$.budget') AS FLOAT64) as budget,
    CAST(JSON_VALUE(data, '$.spent') AS FLOAT64) as spent,
    occurred_at,
    ROW_NUMBER() OVER (
      PARTITION BY JSON_VALUE(data, '$.project_id')
      ORDER BY occurred_at DESC
    ) as rn
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type IN ('project.started', 'project.updated', 'project.completed')
),
latest_projects AS (
  SELECT *
  FROM project_events
  WHERE rn = 1
),
task_stats AS (
  SELECT
    JSON_VALUE(data, '$.project_id') as project_id,
    COUNT(DISTINCT JSON_VALUE(data, '$.task_id')) as total_tasks,
    COUNTIF(JSON_VALUE(data, '$.status') = 'completed') as completed_tasks,
    COUNTIF(
      JSON_VALUE(data, '$.status') != 'completed'
      AND PARSE_DATE('%Y-%m-%d', JSON_VALUE(data, '$.due_date')) < CURRENT_DATE()
    ) as overdue_tasks
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type IN ('task.created', 'task.updated', 'task.completed')
  GROUP BY project_id
),
milestone_stats AS (
  SELECT
    JSON_VALUE(data, '$.project_id') as project_id,
    COUNT(DISTINCT JSON_VALUE(data, '$.milestone_id')) as total_milestones,
    COUNTIF(JSON_VALUE(data, '$.status') = 'completed') as completed_milestones
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type IN ('milestone.created', 'milestone.completed')
  GROUP BY project_id
)
SELECT
  lp.project_id,
  lp.project_name,
  lp.account_id,
  lp.status,
  -- Health score calculation (0-100)
  CAST(
    (
      -- Budget health (40%)
      (CASE
        WHEN lp.budget = 0 THEN 100
        WHEN lp.spent / lp.budget < 0.8 THEN 100
        WHEN lp.spent / lp.budget < 1.0 THEN 70
        ELSE 30
      END * 0.4)
      +
      -- Task completion health (30%)
      (CASE
        WHEN ts.total_tasks = 0 THEN 100
        ELSE (ts.completed_tasks / ts.total_tasks) * 100
      END * 0.3)
      +
      -- Overdue tasks penalty (30%)
      (CASE
        WHEN ts.overdue_tasks = 0 THEN 100
        WHEN ts.overdue_tasks < 3 THEN 70
        WHEN ts.overdue_tasks < 5 THEN 40
        ELSE 10
      END * 0.3)
    ) AS INT64
  ) as health_score,
  -- Budget utilization percentage
  SAFE_DIVIDE(lp.spent, lp.budget) * 100 as budget_utilization,
  -- Schedule variance (placeholder - needs milestone dates)
  0.0 as schedule_variance,
  -- Risk count (placeholder - needs risk events)
  0 as risk_count,
  COALESCE(ts.overdue_tasks, 0) as overdue_tasks,
  -- Milestone completion rate
  CASE
    WHEN COALESCE(ms.total_milestones, 0) = 0 THEN 0.0
    ELSE SAFE_DIVIDE(ms.completed_milestones, ms.total_milestones) * 100
  END as milestone_completion_rate,
  lp.occurred_at as last_updated
FROM latest_projects lp
LEFT JOIN task_stats ts ON lp.project_id = ts.project_id
LEFT JOIN milestone_stats ms ON lp.project_id = ms.project_id
WHERE lp.status IN ('active', 'at_risk', 'on_hold');

-- ============================================================================
-- AR Aging View
-- ============================================================================

CREATE OR REPLACE MATERIALIZED VIEW `${PROJECT_ID}.agency_os.mv_ar_aging`
PARTITION BY DATE(report_date)
CLUSTER BY account_id
AS
WITH invoice_events AS (
  SELECT
    JSON_VALUE(data, '$.invoice_id') as invoice_id,
    account_id,
    CAST(JSON_VALUE(data, '$.amount') AS FLOAT64) as amount,
    PARSE_DATE('%Y-%m-%d', JSON_VALUE(data, '$.due_date')) as due_date,
    occurred_at,
    ROW_NUMBER() OVER (
      PARTITION BY JSON_VALUE(data, '$.invoice_id')
      ORDER BY occurred_at DESC
    ) as rn
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'invoice.issued'
),
latest_invoices AS (
  SELECT *
  FROM invoice_events
  WHERE rn = 1
),
payments AS (
  SELECT
    JSON_VALUE(data, '$.invoice_id') as invoice_id,
    SUM(CAST(JSON_VALUE(data, '$.amount') AS FLOAT64)) as paid_amount
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'payment.received'
  GROUP BY invoice_id
)
SELECT
  li.account_id,
  -- Current (0-30 days)
  SUM(
    CASE
      WHEN DATE_DIFF(CURRENT_DATE(), li.due_date, DAY) BETWEEN 0 AND 30
      THEN li.amount - COALESCE(p.paid_amount, 0)
      ELSE 0
    END
  ) as current_0_30,
  -- 31-60 days
  SUM(
    CASE
      WHEN DATE_DIFF(CURRENT_DATE(), li.due_date, DAY) BETWEEN 31 AND 60
      THEN li.amount - COALESCE(p.paid_amount, 0)
      ELSE 0
    END
  ) as days_31_60,
  -- 61-90 days
  SUM(
    CASE
      WHEN DATE_DIFF(CURRENT_DATE(), li.due_date, DAY) BETWEEN 61 AND 90
      THEN li.amount - COALESCE(p.paid_amount, 0)
      ELSE 0
    END
  ) as days_61_90,
  -- Over 90 days
  SUM(
    CASE
      WHEN DATE_DIFF(CURRENT_DATE(), li.due_date, DAY) > 90
      THEN li.amount - COALESCE(p.paid_amount, 0)
      ELSE 0
    END
  ) as days_over_90,
  -- Total AR
  SUM(li.amount - COALESCE(p.paid_amount, 0)) as total_ar,
  CURRENT_DATE() as report_date
FROM latest_invoices li
LEFT JOIN payments p ON li.invoice_id = p.invoice_id
WHERE li.amount > COALESCE(p.paid_amount, 0)  -- Only unpaid/partially paid
GROUP BY li.account_id;

-- ============================================================================
-- Client Portal View
-- ============================================================================

CREATE OR REPLACE MATERIALIZED VIEW `${PROJECT_ID}.agency_os.mv_client_portal`
PARTITION BY DATE(last_activity)
CLUSTER BY account_id
AS
WITH account_info AS (
  SELECT
    JSON_VALUE(data, '$.account_id') as account_id,
    JSON_VALUE(data, '$.name') as account_name,
    JSON_VALUE(data, '$.primary_contact_name') as primary_contact_name,
    JSON_VALUE(data, '$.primary_contact_email') as primary_contact_email,
    occurred_at,
    ROW_NUMBER() OVER (
      PARTITION BY JSON_VALUE(data, '$.account_id')
      ORDER BY occurred_at DESC
    ) as rn
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'account.created'
),
project_counts AS (
  SELECT
    account_id,
    COUNT(DISTINCT JSON_VALUE(data, '$.project_id')) as active_projects
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'project.started'
    AND JSON_VALUE(data, '$.status') = 'active'
  GROUP BY account_id
),
deliverable_counts AS (
  SELECT
    account_id,
    COUNT(DISTINCT JSON_VALUE(data, '$.deliverable_id')) as pending_deliverables
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'deliverable.submitted'
    AND JSON_VALUE(data, '$.status') = 'pending'
  GROUP BY account_id
),
invoice_counts AS (
  SELECT
    account_id,
    COUNT(DISTINCT JSON_VALUE(data, '$.invoice_id')) as overdue_invoices,
    SUM(CAST(JSON_VALUE(data, '$.amount') AS FLOAT64)) as total_ar
  FROM `${PROJECT_ID}.agency_os.domain_events`
  WHERE event_type = 'invoice.issued'
    AND PARSE_DATE('%Y-%m-%d', JSON_VALUE(data, '$.due_date')) < CURRENT_DATE()
  GROUP BY account_id
)
SELECT
  ai.account_id,
  ai.account_name,
  COALESCE(pc.active_projects, 0) as active_projects,
  COALESCE(dc.pending_deliverables, 0) as pending_deliverables,
  COALESCE(ic.overdue_invoices, 0) as overdue_invoices,
  COALESCE(ic.total_ar, 0.0) as total_ar,
  ai.occurred_at as last_activity,
  ai.primary_contact_name,
  ai.primary_contact_email
FROM account_info ai
LEFT JOIN project_counts pc ON ai.account_id = pc.account_id
LEFT JOIN deliverable_counts dc ON ai.account_id = dc.account_id
LEFT JOIN invoice_counts ic ON ai.account_id = ic.account_id
WHERE ai.rn = 1;

-- ============================================================================
-- Usage Instructions
-- ============================================================================

-- 1. Replace ${PROJECT_ID} with your actual GCP project ID:
--    sed 's/${PROJECT_ID}/your-project-id/g' bigquery_views.sql > bigquery_views_filled.sql

-- 2. Run the SQL file:
--    bq query --use_legacy_sql=false < bigquery_views_filled.sql

-- 3. Verify views were created:
--    bq ls --project_id=your-project-id agency_os

-- 4. Test queries:
--    bq query --use_legacy_sql=false 'SELECT * FROM `your-project-id.agency_os.mv_pipeline` LIMIT 10'

-- 5. Monitor materialized view refresh:
--    bq show --format=prettyjson your-project-id:agency_os.mv_pipeline

-- Note: BigQuery materialized views refresh automatically, but the first
-- refresh happens asynchronously. Allow 5-10 minutes for initial data population.
