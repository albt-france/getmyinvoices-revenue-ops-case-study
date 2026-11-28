-- 07_billing_reconciliation.sql : subscriptions <-> invoices <-> CRM. E3.
-- MRR from invoices for month M = monthly invoices dated in M + annual invoices dated in the 12 months up to M / 12
-- (subscription changes take effect on billing anniversaries, so both sides describe the same month-end state).
CREATE OR REPLACE TABLE inv_mrr AS
WITH inv AS (
  SELECT 'dedup' AS version, * FROM stg_invoices
  UNION ALL SELECT 'raw', invoice_id, account_id, invoice_date::DATE, plan, billing_period, amount_net, vat FROM raw_invoices)
SELECT m.month, i.version,
       sum(CASE WHEN i.billing_period = 'monthly' AND strftime(i.invoice_date, '%Y-%m') = m.month THEN i.amount_net
                WHEN i.billing_period = 'annual' AND i.invoice_date > m.month_end - INTERVAL 12 MONTH
                     AND i.invoice_date <= m.month_end THEN i.amount_net / 12 ELSE 0 END) AS mrr
FROM months m JOIN inv i ON i.invoice_date <= m.month_end AND i.invoice_date > m.month_end - INTERVAL 12 MONTH
GROUP BY ALL;

CREATE OR REPLACE TABLE out_mrr_reconciliation AS
WITH sub_new AS (
  SELECT strftime(start_date, '%Y-%m') AS month, sum(mrr_reported) AS new_rows_reported, sum(mrr_net) AS new_rows_fixed
  FROM stg_subscriptions GROUP BY 1),
inv_new AS (  -- first invoice of each subscription row = the MRR it opens, seen from billing
  SELECT strftime(s.start_date, '%Y-%m') AS month,
         sum(CASE WHEN i.billing_period = 'annual' THEN i.amount_net / 12 ELSE i.amount_net END) AS new_rows_invoiced
  FROM stg_subscriptions s JOIN stg_invoices i ON i.account_id = s.account_id AND i.invoice_date = s.start_date
  GROUP BY 1),
dups AS (SELECT strftime(invoice_date::DATE, '%Y-%m') AS month, count(*) - count(DISTINCT invoice_id) AS dup_invoices
         FROM raw_invoices GROUP BY 1)
SELECT k.month, k.mrr_reported, k.mrr AS mrr_subs_fixed,
       round(d.mrr, 2) AS mrr_invoices, round(r.mrr, 2) AS mrr_invoices_raw,
       round(k.mrr_reported / d.mrr - 1, 4) AS gap_reported_vs_invoices,
       round(k.mrr / d.mrr - 1, 4) AS gap_fixed_vs_invoices,
       round(sn.new_rows_reported, 2) AS new_rows_reported, round(inn.new_rows_invoiced, 2) AS new_rows_invoiced,
       round(sn.new_rows_reported / inn.new_rows_invoiced - 1, 4) AS gap_new_rows,
       coalesce(dups.dup_invoices, 0) AS dup_invoices,
       (abs(k.mrr_reported / d.mrr - 1) > 0.02 OR abs(sn.new_rows_reported / inn.new_rows_invoiced - 1) > 0.02
        OR coalesce(dups.dup_invoices, 0) > 0) AS flag
FROM out_kpi_monthly k
JOIN inv_mrr d ON d.month = k.month AND d.version = 'dedup'
JOIN inv_mrr r ON r.month = k.month AND r.version = 'raw'
LEFT JOIN sub_new sn ON sn.month = k.month LEFT JOIN inv_new inn ON inn.month = k.month
LEFT JOIN dups ON dups.month = k.month
ORDER BY k.month;

CREATE OR REPLACE TABLE out_crm_reconciliation AS
SELECT count(*) AS complete_trials,
       sum(paid::INT) AS paid_billing, sum(crm_converted_flag) AS paid_crm,
       sum((crm_converted_flag = 1 AND NOT paid)::INT) AS crm_won_not_billed,
       sum((crm_converted_flag = 0 AND paid)::INT) AS billed_not_flagged,
       round(sum(((crm_converted_flag = 1) <> paid)::INT) / count(*), 4) AS mismatch_rate
FROM trial_facts WHERE complete;

CREATE OR REPLACE TABLE out_e3_summary AS
SELECT (SELECT min(month) FROM out_mrr_reconciliation WHERE flag) AS first_flag_month,
       (SELECT count(*) FROM out_mrr_reconciliation WHERE flag AND month < '2025-09') AS flags_before_sep_2025,
       (SELECT min(month) FROM out_mrr_reconciliation WHERE gap_reported_vs_invoices > 0.02) AS first_stock_gap_month,
       (SELECT gap_reported_vs_invoices FROM out_mrr_reconciliation WHERE month = '2026-10') AS overstatement_oct_2026,
       (SELECT round(mrr_reported - mrr_subs_fixed, 2) FROM out_mrr_reconciliation WHERE month = '2026-10') AS overstatement_eur_oct_2026,
       (SELECT round(avg(gap_reported_vs_invoices), 4) FROM out_mrr_reconciliation WHERE month >= '2025-09') AS avg_overstatement_since_sep_2025,
       (SELECT max(abs(gap_fixed_vs_invoices)) FROM out_mrr_reconciliation) AS max_gap_after_fix,
       (SELECT sum(dup_invoices) FROM out_mrr_reconciliation) AS dup_invoices,
       (SELECT min(month) FROM out_mrr_reconciliation WHERE dup_invoices > 0) AS first_dup_month;
