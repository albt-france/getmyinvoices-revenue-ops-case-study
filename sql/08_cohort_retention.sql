-- 08_cohort_retention.sql : account and revenue retention by first-paid quarter; trailing-12-month NRR and GRR.
CREATE OR REPLACE TABLE first_paid AS
SELECT account_id, min(month) AS cohort_month FROM mrr_moves WHERE move = 'new' GROUP BY 1;

CREATE OR REPLACE TABLE out_cohort_retention AS
WITH b AS (
  SELECT f.account_id, strftime(strptime(f.cohort_month || '-01', '%Y-%m-%d'), '%Y') || 'Q'
         || quarter(strptime(f.cohort_month || '-01', '%Y-%m-%d')) AS cohort, f.cohort_month, m0.mrr AS mrr0
  FROM first_paid f JOIN acct_mrr m0 ON m0.account_id = f.account_id AND m0.month = f.cohort_month),
k AS (
  SELECT b.cohort, b.account_id, b.mrr0,
         date_diff('month', strptime(b.cohort_month || '-01', '%Y-%m-%d'), strptime(a.month || '-01', '%Y-%m-%d')) AS months_since,
         a.mrr
  FROM b JOIN acct_mrr a USING (account_id) WHERE a.month >= b.cohort_month),
size AS (SELECT cohort, count(*) AS accounts, sum(mrr0) AS mrr0 FROM b GROUP BY 1)
SELECT k.cohort, k.months_since, s.accounts, count(*) AS retained_accounts,
       round(count(*) / s.accounts, 4) AS account_retention, round(sum(k.mrr) / s.mrr0, 4) AS revenue_retention
FROM k JOIN size s USING (cohort)
WHERE k.months_since <= 24
GROUP BY k.cohort, k.months_since, s.accounts, s.mrr0
HAVING count(*) >= 5
ORDER BY 1, 2;

CREATE OR REPLACE TABLE out_nrr_grr AS
WITH p AS (
  SELECT c.month, b.account_id, b.mrr AS mrr_base, coalesce(c2.mrr, 0) AS mrr_now
  FROM months c
  JOIN acct_mrr b ON b.month = strftime(strptime(c.month || '-01', '%Y-%m-%d') - INTERVAL 12 MONTH, '%Y-%m')
  LEFT JOIN acct_mrr c2 ON c2.account_id = b.account_id AND c2.month = c.month)
SELECT month, count(*) AS base_accounts, round(sum(mrr_now) / sum(mrr_base), 4) AS nrr,
       round(sum(least(mrr_now, mrr_base)) / sum(mrr_base), 4) AS grr
FROM p GROUP BY 1 ORDER BY 1;
