-- AR Aging Materialized View
--
-- Accounts receivable aging report showing outstanding invoices by age bucket.

DROP MATERIALIZED VIEW IF EXISTS mv_ar_aging CASCADE;

CREATE MATERIALIZED VIEW mv_ar_aging AS
WITH invoice_payments AS (
    -- Calculate total payments per invoice
    SELECT
        invoice_id,
        SUM(amount) AS total_paid
    FROM v_payments_received
    GROUP BY invoice_id
),
invoice_balances AS (
    -- Calculate outstanding balance per invoice
    SELECT
        i.invoice_id,
        i.project_id,
        i.invoice_type,
        i.amount AS invoice_amount,
        COALESCE(p.total_paid, 0) AS amount_paid,
        i.amount - COALESCE(p.total_paid, 0) AS balance,
        i.due_date,
        i.issued_at,
        i.client_id,
        i.account_id,
        -- Calculate days overdue
        CASE
            WHEN i.due_date < CURRENT_DATE
            THEN EXTRACT(DAY FROM CURRENT_DATE - i.due_date)
            ELSE 0
        END AS days_overdue,
        -- Determine status
        CASE
            WHEN i.amount - COALESCE(p.total_paid, 0) <= 0 THEN 'Paid'
            WHEN i.due_date < CURRENT_DATE THEN 'Overdue'
            WHEN i.due_date - CURRENT_DATE <= 7 THEN 'Due Soon'
            ELSE 'Current'
        END AS status,
        -- Aging bucket
        CASE
            WHEN i.amount - COALESCE(p.total_paid, 0) <= 0 THEN 'Paid'
            WHEN EXTRACT(DAY FROM CURRENT_DATE - i.due_date) <= 0 THEN 'Current'
            WHEN EXTRACT(DAY FROM CURRENT_DATE - i.due_date) <= 30 THEN '1-30 Days'
            WHEN EXTRACT(DAY FROM CURRENT_DATE - i.due_date) <= 60 THEN '31-60 Days'
            WHEN EXTRACT(DAY FROM CURRENT_DATE - i.due_date) <= 90 THEN '61-90 Days'
            ELSE '90+ Days'
        END AS aging_bucket
    FROM v_invoices_issued i
    LEFT JOIN invoice_payments p ON i.invoice_id = p.invoice_id
)
SELECT
    invoice_id,
    project_id,
    client_id,
    account_id,
    invoice_type,
    invoice_amount,
    amount_paid,
    balance,
    due_date,
    issued_at,
    days_overdue,
    status,
    aging_bucket,
    -- Risk indicator
    CASE
        WHEN balance > 0 AND days_overdue > 90 THEN 'High Risk'
        WHEN balance > 0 AND days_overdue > 60 THEN 'Medium Risk'
        WHEN balance > 0 AND days_overdue > 30 THEN 'Low Risk'
        ELSE 'No Risk'
    END AS risk_level
FROM invoice_balances
WHERE balance > 0  -- Only unpaid invoices
ORDER BY days_overdue DESC, invoice_amount DESC;

-- Summary view by account
DROP MATERIALIZED VIEW IF EXISTS mv_ar_aging_by_account CASCADE;

CREATE MATERIALIZED VIEW mv_ar_aging_by_account AS
SELECT
    account_id,
    COUNT(*) AS total_invoices,
    SUM(invoice_amount) AS total_invoiced,
    SUM(amount_paid) AS total_paid,
    SUM(balance) AS total_outstanding,
    -- Aging buckets
    SUM(CASE WHEN aging_bucket = 'Current' THEN balance ELSE 0 END) AS current,
    SUM(CASE WHEN aging_bucket = '1-30 Days' THEN balance ELSE 0 END) AS days_1_30,
    SUM(CASE WHEN aging_bucket = '31-60 Days' THEN balance ELSE 0 END) AS days_31_60,
    SUM(CASE WHEN aging_bucket = '61-90 Days' THEN balance ELSE 0 END) AS days_61_90,
    SUM(CASE WHEN aging_bucket = '90+ Days' THEN balance ELSE 0 END) AS days_90_plus,
    -- Oldest invoice
    MAX(days_overdue) AS oldest_days_overdue,
    -- Average days overdue
    AVG(days_overdue) AS avg_days_overdue
FROM mv_ar_aging
GROUP BY account_id;

-- Create indexes
CREATE INDEX idx_ar_aging_client ON mv_ar_aging(client_id);
CREATE INDEX idx_ar_aging_account ON mv_ar_aging(account_id);
CREATE INDEX idx_ar_aging_status ON mv_ar_aging(status);
CREATE INDEX idx_ar_aging_bucket ON mv_ar_aging(aging_bucket);
CREATE INDEX idx_ar_aging_risk ON mv_ar_aging(risk_level);
