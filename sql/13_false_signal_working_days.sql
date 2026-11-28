-- 13_false_signal_working_days.sql : F1. New MRR month on month, raw and per working day (Nager.Date national
-- holidays, per country). Alert: raw month-on-month drop of 3 % or more. Escalate only if the per-working-day
-- rate also falls below its trailing 6-month mean minus 2 standard deviations (a control-chart rule).
CREATE OR REPLACE TABLE out_false_signal AS
WITH c AS (
  SELECT n.month, n.country, sum(n.new_mrr) AS new_mrr, w.working_days
  FROM new_accounts n JOIN pub_working_days w USING (month, country) GROUP BY ALL),
m AS (SELECT month, sum(new_mrr) AS new_mrr, sum(new_mrr / working_days) AS new_mrr_per_wd,
             max(working_days) FILTER (WHERE country = 'DE') AS de_working_days FROM c GROUP BY 1),
x AS (SELECT *, lag(new_mrr) OVER (ORDER BY month) AS prev, lag(new_mrr_per_wd) OVER (ORDER BY month) AS prev_wd,
            avg(new_mrr_per_wd) OVER (ORDER BY month ROWS BETWEEN 6 PRECEDING AND 1 PRECEDING) AS ctl_mean,
            stddev_samp(new_mrr_per_wd) OVER (ORDER BY month ROWS BETWEEN 6 PRECEDING AND 1 PRECEDING) AS ctl_sd FROM m)
SELECT month, round(new_mrr, 2) AS new_mrr, de_working_days, round(new_mrr_per_wd, 2) AS new_mrr_per_wd,
       round(new_mrr / prev - 1, 4) AS mom_raw, round(new_mrr_per_wd / prev_wd - 1, 4) AS mom_per_wd,
       round(ctl_mean - 2 * ctl_sd, 2) AS control_lower_limit,
       coalesce(new_mrr / prev - 1 <= -0.03, false) AS raw_alert,
       coalesce(new_mrr / prev - 1 <= -0.03 AND new_mrr_per_wd < ctl_mean - 2 * ctl_sd, false) AS escalate
FROM x WHERE month >= '2024-02' ORDER BY month;
