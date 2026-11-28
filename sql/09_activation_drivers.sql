-- 09_activation_drivers.sql : (E5) activation (>= 3 portals in the first 7 days) vs conversion, raw and
-- at equal segment; (E4) churn-model feature table with a leakage check: a feature must be dated on or
-- before the prediction (snapshot) date. src/churn_model.py fits the models on churn_features.
CREATE OR REPLACE TABLE out_activation_segment AS
SELECT segment, activated, count(*) AS trials, sum(paid::INT) AS paid, round(avg(paid::INT), 4) AS conv
FROM trial_facts WHERE complete GROUP BY ALL ORDER BY ALL;

CREATE OR REPLACE TABLE out_activation_gap AS
WITH s AS (
  SELECT segment, count(*) AS n,
         avg(CASE WHEN activated THEN paid::INT END) AS c1, avg(CASE WHEN NOT activated THEN paid::INT END) AS c0
  FROM trial_facts WHERE complete GROUP BY 1),
raw AS (
  SELECT avg(CASE WHEN activated THEN paid::INT END) AS c1, avg(CASE WHEN NOT activated THEN paid::INT END) AS c0,
         avg(activated::INT) AS act_rate
  FROM trial_facts WHERE complete)
SELECT round(raw.c1, 4) AS conv_activated, round(raw.c0, 4) AS conv_not_activated,
       round(100 * (raw.c1 - raw.c0), 2) AS raw_gap_pts,
       round(100 * sum((s.c1 - s.c0) * s.n) / sum(s.n), 2) AS segment_adjusted_gap_pts,
       round(sum((s.c1 - s.c0) * s.n) / sum(s.n) / (raw.c1 - raw.c0), 3) AS adjusted_share_of_raw,
       round(raw.act_rate, 4) AS activation_rate
FROM s, raw GROUP BY raw.c1, raw.c0, raw.act_rate;

-- churn feature table: quarterly snapshots, label = churn in the next 90 days
CREATE OR REPLACE TABLE churn_features AS
WITH snaps AS (
  SELECT d::DATE AS snapshot FROM (VALUES (DATE '2025-03-31'), (DATE '2025-06-30'), (DATE '2025-09-30'),
                                          (DATE '2025-12-31'), (DATE '2026-03-31'), (DATE '2026-06-30')) t(d)),
base AS (
  SELECT s.snapshot, a.account_id, a.mrr, a.tier
  FROM snaps s JOIN acct_mrr a ON a.month = strftime(s.snapshot, '%Y-%m')),
sub AS (SELECT account_id, min(start_date) AS first_start, max(billing_period) AS billing_period
        FROM stg_subscriptions GROUP BY 1),
prod AS (
  SELECT b.snapshot, b.account_id,
         avg(CASE WHEN p.week_start > b.snapshot - 28 THEN p.invoices_retrieved END) AS inv_4w,
         avg(CASE WHEN p.week_start <= b.snapshot - 28 THEN p.invoices_retrieved END) AS inv_prev_8w,
         max(p.portals_connected) AS portals
  FROM base b JOIN stg_product p ON p.account_id = b.account_id
   AND p.week_start > b.snapshot - 84 AND p.week_start <= b.snapshot - 6
  GROUP BY ALL),
tk AS (
  SELECT b.snapshot, b.account_id,
         count(*) FILTER (WHERE t.ticket_date > b.snapshot - 90 AND t.ticket_date <= b.snapshot) AS tickets_90d,
         arg_max(t.category, t.ticket_date) FILTER (WHERE t.ticket_date <= b.snapshot) AS last_cat_asof,
         -- the legacy feature: "last ticket category" pulled from the CRM after the label window closed
         arg_max(t.category, t.ticket_date) FILTER (WHERE t.ticket_date <= b.snapshot + 90) AS last_cat_leaky,
         max(t.ticket_date) FILTER (WHERE t.ticket_date <= b.snapshot + 90) AS last_ticket_date_leaky
  FROM base b JOIN stg_tickets t ON t.account_id = b.account_id
  GROUP BY ALL)
SELECT b.snapshot, b.account_id, c.segment, c.country, sub.billing_period, b.tier, b.mrr,
       date_diff('day', sub.first_start, b.snapshot) / 30.4 AS tenure_months,
       coalesce(prod.inv_4w, 0) AS inv_4w, coalesce(prod.inv_prev_8w, 0) AS inv_prev_8w,
       coalesce(prod.inv_4w, 0) / (coalesce(prod.inv_prev_8w, 0) + 1) AS inv_trend,
       coalesce(prod.portals, 0) AS portals, coalesce(tk.tickets_90d, 0) AS tickets_90d,
       coalesce(tk.last_cat_asof, 'none') AS last_cat_asof, coalesce(tk.last_cat_leaky, 'none') AS last_cat_leaky,
       tk.last_ticket_date_leaky,
       coalesce(ch.churn_date > b.snapshot AND ch.churn_date <= b.snapshot + 90, false) AS churn_90d
FROM base b JOIN stg_accounts c USING (account_id) JOIN sub USING (account_id)
LEFT JOIN prod USING (snapshot, account_id) LEFT JOIN tk USING (snapshot, account_id)
LEFT JOIN stg_churn ch USING (account_id);

-- leakage rule: share of rows whose feature value is dated AFTER the snapshot, and the AUC of a single flag
-- (for a binary score, AUC = (TPR + TNR) / 2)
CREATE OR REPLACE TABLE out_leakage_check AS
WITH f AS (
  SELECT 'last_cat_leaky' AS feature, last_cat_leaky = 'cancellation' AS flag, churn_90d,
         last_ticket_date_leaky > snapshot AS after_snapshot FROM churn_features
  UNION ALL
  SELECT 'last_cat_asof', last_cat_asof = 'cancellation', churn_90d, false FROM churn_features)
SELECT feature, count(*) AS rows, sum(churn_90d::INT) AS positives,
       round(avg(CASE WHEN flag THEN after_snapshot::INT END), 4) AS share_flag_dated_after_snapshot,
       round(avg(CASE WHEN churn_90d THEN flag::INT END), 4) AS tpr,
       round(avg(CASE WHEN NOT churn_90d THEN flag::INT END), 4) AS fpr,
       round((avg(CASE WHEN churn_90d THEN flag::INT END) + 1 - avg(CASE WHEN NOT churn_90d THEN flag::INT END)) / 2, 4)
         AS single_flag_auc,
       avg(CASE WHEN flag THEN after_snapshot::INT END) > 0.5 AS leak_flag
FROM f GROUP BY 1 ORDER BY 1;
