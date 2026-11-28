-- 03_metric_layer.sql : the metric dictionary as SQL (docs/metric_dictionary.md uses the same names).
-- trial, activated, paid (billing truth), MRR net of VAT (reconciled), churn in revenue AND in accounts, CAC, payback.
-- Also audits the legacy KPI report (3 planted defects) against these definitions.

-- account x month-end MRR (net of VAT): fixed value (after the E3 fix) and value as exported
CREATE OR REPLACE TABLE acct_mrr AS
WITH m AS (
  SELECT strftime(d, '%Y-%m') AS month, (d + INTERVAL 1 MONTH - INTERVAL 1 DAY)::DATE AS month_end
  FROM range(TIMESTAMP '2023-12-01', TIMESTAMP '2026-11-01', INTERVAL 1 MONTH) t(d))
SELECT m.month, m.month_end, s.account_id, sum(s.mrr_net) AS mrr, sum(s.mrr_reported) AS mrr_reported,
       max(s.tier) AS tier
FROM m JOIN stg_subscriptions s ON s.start_date <= m.month_end AND (s.end_date IS NULL OR s.end_date > m.month_end)
GROUP BY ALL;

-- MRR movements per account and month (new / expansion / contraction / churn), on the fixed MRR
CREATE OR REPLACE TABLE mrr_moves AS
WITH grid AS (
  SELECT m.month, a.account_id FROM months m CROSS JOIN (SELECT DISTINCT account_id FROM acct_mrr) a),
x AS (
  SELECT g.month, g.account_id, coalesce(c.mrr, 0) AS cur,
         coalesce(p.mrr, 0) AS prev
  FROM grid g
  LEFT JOIN acct_mrr c ON c.account_id = g.account_id AND c.month = g.month
  LEFT JOIN acct_mrr p ON p.account_id = g.account_id
       AND p.month = strftime(strptime(g.month || '-01', '%Y-%m-%d') - INTERVAL 1 MONTH, '%Y-%m'))
SELECT x.*, a.country, a.segment,
       CASE WHEN prev = 0 AND cur > 0 THEN 'new' WHEN prev > 0 AND cur = 0 THEN 'churn'
            WHEN cur > prev THEN 'expansion' WHEN cur < prev THEN 'contraction' ELSE 'flat' END AS move
FROM x JOIN stg_accounts a USING (account_id)
WHERE cur > 0 OR prev > 0;

CREATE OR REPLACE TABLE out_kpi_monthly AS
WITH f AS (
  SELECT month, count(*) AS trials, sum(activated::INT) AS activated, sum(paid::INT) AS paid, bool_and(complete) AS complete
  FROM trial_facts GROUP BY 1),
v AS (SELECT month, sum(clicks) AS visits, sum(spend_eur) AS spend FROM stg_spend GROUP BY 1),
l AS (SELECT strftime(lead_date, '%Y-%m') AS month, count(*) AS leads FROM stg_leads GROUP BY 1),
mv AS (
  SELECT month,
         sum(CASE WHEN move = 'new' THEN cur END) AS new_mrr,
         sum(CASE WHEN move = 'expansion' THEN cur - prev END) AS expansion_mrr,
         sum(CASE WHEN move = 'contraction' THEN prev - cur END) AS contraction_mrr,
         sum(CASE WHEN move = 'churn' THEN prev END) AS churned_mrr,
         sum(prev) AS start_mrr, sum(cur) AS mrr,
         count(*) FILTER (WHERE move = 'new') AS new_accounts,
         count(*) FILTER (WHERE move = 'churn') AS churned_accounts,
         count(*) FILTER (WHERE prev > 0) AS start_accounts,
         count(*) FILTER (WHERE cur > 0) AS active_accounts
  FROM mrr_moves GROUP BY 1),
rep AS (SELECT month, sum(mrr_reported) AS mrr_reported FROM acct_mrr GROUP BY 1)
SELECT m.month, v.visits, l.leads, f.trials, f.activated, f.paid, f.complete AS cohort_complete,
       round(f.activated / f.trials, 4) AS activation_rate,
       CASE WHEN f.complete THEN round(f.paid / f.trials, 4) END AS trial_to_paid,
       round(mv.mrr, 2) AS mrr, round(rep.mrr_reported, 2) AS mrr_reported,
       round(mv.start_mrr, 2) AS start_mrr, round(mv.new_mrr, 2) AS new_mrr,
       round(mv.expansion_mrr, 2) AS expansion_mrr, round(mv.contraction_mrr, 2) AS contraction_mrr,
       round(mv.churned_mrr, 2) AS churned_mrr,
       round(mv.churned_mrr / mv.start_mrr, 4) AS revenue_churn_rate,
       round((mv.churned_mrr + mv.contraction_mrr) / mv.start_mrr, 4) AS gross_revenue_churn_rate,
       round(mv.churned_accounts / mv.start_accounts, 4) AS logo_churn_rate,
       mv.new_accounts, mv.churned_accounts, mv.active_accounts,
       round(v.spend, 2) AS spend, round(v.spend / mv.new_accounts, 2) AS cac,
       round(mv.new_mrr / mv.new_accounts, 2) AS arpa_new,
       round(v.spend / mv.new_accounts / (mv.new_mrr / mv.new_accounts * 0.80), 1) AS payback_months
FROM months m LEFT JOIN f USING (month) LEFT JOIN v USING (month) LEFT JOIN l USING (month)
LEFT JOIN mv USING (month) LEFT JOIN rep USING (month)
ORDER BY m.month;

-- legacy KPI report audit (M6): 3 planted defects measured month by month
CREATE OR REPLACE TABLE out_legacy_audit AS
WITH lr AS (
  SELECT month,
         max(CASE WHEN section = 'marketing' AND metric = 'conversion_rate' THEN value END) AS legacy_conv_marketing,
         max(CASE WHEN section = 'sales' AND metric = 'conversion_rate' THEN value END) AS legacy_conv_sales,
         max(CASE WHEN metric = 'mrr_eur' THEN value END) AS legacy_mrr,
         max(CASE WHEN metric = 'churn_rate' THEN value END) AS legacy_churn
  FROM raw_legacy_report GROUP BY 1),
vat AS (
  SELECT a.month, sum(CASE WHEN c.country = 'DE' THEN a.mrr_reported * 0.19 ELSE 0 END) AS vat_part
  FROM acct_mrr a JOIN stg_accounts c USING (account_id) GROUP BY 1)
SELECT lr.month, lr.legacy_conv_marketing, lr.legacy_conv_sales, k.trial_to_paid,
       lr.legacy_mrr, k.mrr AS mrr_net_reconciled, k.mrr_reported,
       round(vat.vat_part, 2) AS vat_part_eur, round(k.mrr_reported - k.mrr, 2) AS billing_export_part_eur,
       round(lr.legacy_mrr / k.mrr - 1, 4) AS legacy_mrr_overstatement,
       lr.legacy_churn, k.logo_churn_rate, k.revenue_churn_rate
FROM lr JOIN out_kpi_monthly k USING (month) JOIN vat USING (month)
ORDER BY lr.month;

CREATE OR REPLACE TABLE out_legacy_defects AS
SELECT 'D1' AS defect, 'conversion_rate means paid/visits in marketing and paid/trials in sales' AS issue,
       round(avg(legacy_conv_marketing), 4) AS legacy_value_a, round(avg(legacy_conv_sales), 4) AS legacy_value_b,
       round(avg(trial_to_paid), 4) AS correct_value,
       'one definition: paid (billing) within trial end + 10 days / trials started, by trial cohort' AS fix
FROM out_legacy_audit WHERE trial_to_paid IS NOT NULL
UNION ALL
SELECT 'D2', 'MRR includes 19 % German VAT (gross) and the raw billing export (annual plans x12)',
       (SELECT legacy_mrr FROM out_legacy_audit WHERE month = '2026-10'),
       (SELECT round(legacy_mrr / mrr_net_reconciled - 1, 4) FROM out_legacy_audit WHERE month = '2026-10'),
       (SELECT mrr_net_reconciled FROM out_legacy_audit WHERE month = '2026-10'),
       'MRR net of VAT from reconciled subscriptions (annual MRR = annual price / 12)'
UNION ALL
SELECT 'D3', 'churn_rate labelled MRR churn but computed on accounts',
       round(avg(legacy_churn), 4), round(avg(logo_churn_rate), 4), round(avg(revenue_churn_rate), 4),
       'report both: logo churn (accounts) and revenue churn (churned MRR / start MRR)'
FROM out_legacy_audit WHERE month >= '2024-02';
