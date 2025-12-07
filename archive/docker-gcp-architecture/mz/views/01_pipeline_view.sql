-- Pipeline Materialized View
--
-- Real-time sales pipeline showing opportunities with their current stage,
-- proposal status, and contract signing information.

DROP MATERIALIZED VIEW IF EXISTS mv_pipeline CASCADE;

CREATE MATERIALIZED VIEW mv_pipeline AS
WITH latest_stages AS (
    -- Get the latest stage for each opportunity
    SELECT DISTINCT ON (opportunity_id)
        opportunity_id,
        new_stage AS current_stage,
        changed_at AS stage_changed_at
    FROM v_opportunity_stage_changes
    ORDER BY opportunity_id, changed_at DESC
),
proposal_info AS (
    -- Get proposal information
    SELECT
        pd.opportunity_id,
        pd.proposal_id,
        pd.total AS proposal_amount,
        ps.shared_at AS last_shared_at,
        psg.signed_at AS signed_at
    FROM v_proposals_drafted pd
    LEFT JOIN v_proposals_shared ps ON pd.proposal_id = ps.proposal_id
    LEFT JOIN v_proposals_signed psg ON pd.proposal_id = psg.proposal_id
)
SELECT
    o.opportunity_id,
    o.account_id,
    a.name AS account_name,
    a.industry,
    o.name AS opportunity_name,
    o.amount,
    COALESCE(ls.current_stage, o.stage) AS stage,
    o.probability,
    o.created_at,
    p.proposal_id,
    p.last_shared_at AS proposal_shared_at,
    p.signed_at AS contract_signed_at,
    CASE
        WHEN p.signed_at IS NOT NULL THEN 'Won'
        WHEN COALESCE(ls.current_stage, o.stage) = 'Lost' THEN 'Lost'
        ELSE 'Open'
    END AS pipeline_status,
    -- Weighted amount (amount * probability)
    CAST(o.amount * o.probability / 100.0 AS NUMERIC(10,2)) AS weighted_amount,
    -- Days in current stage
    EXTRACT(DAY FROM NOW() - COALESCE(ls.stage_changed_at, o.created_at)) AS days_in_stage
FROM v_opportunities_created o
LEFT JOIN v_accounts_created a ON o.account_id = a.account_id
LEFT JOIN latest_stages ls ON o.opportunity_id = ls.opportunity_id
LEFT JOIN proposal_info p ON o.opportunity_id = p.opportunity_id
ORDER BY o.created_at DESC;

-- Create indexes for common queries
CREATE INDEX idx_pipeline_account ON mv_pipeline(account_id);
CREATE INDEX idx_pipeline_stage ON mv_pipeline(stage);
CREATE INDEX idx_pipeline_status ON mv_pipeline(pipeline_status);
CREATE INDEX idx_pipeline_created ON mv_pipeline(created_at DESC);
