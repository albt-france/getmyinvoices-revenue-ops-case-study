-- 06_mrr_bridge.sql : MRR bridge (start + new + expansion - contraction - churn = end), net of VAT,
-- on reconciled subscriptions; MRR by country and segment.
CREATE OR REPLACE TABLE out_mrr_bridge AS
SELECT month, start_mrr, new_mrr, expansion_mrr, contraction_mrr, churned_mrr, mrr AS end_mrr,
       round(start_mrr + new_mrr + expansion_mrr - contraction_mrr - churned_mrr - mrr, 2) AS bridge_diff,
       new_accounts, churned_accounts, active_accounts
FROM out_kpi_monthly ORDER BY month;

CREATE OR REPLACE TABLE out_mrr_by_country AS
SELECT a.month, c.country, c.segment, count(*) AS accounts, round(sum(a.mrr), 2) AS mrr
FROM acct_mrr a JOIN stg_accounts c USING (account_id)
WHERE a.month >= '2024-01' GROUP BY ALL ORDER BY ALL;
