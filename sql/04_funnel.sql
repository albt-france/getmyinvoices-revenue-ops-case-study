-- 04_funnel.sql : visits -> leads -> trials -> activated -> paid by month, country and channel;
-- trials by segment; German trials against the public demand index (Wikipedia "E-Rechnung" pageviews). E1.
CREATE OR REPLACE TABLE out_funnel_monthly AS
WITH v AS (SELECT month, country, channel, sum(clicks) AS visits, sum(spend_eur) AS spend FROM stg_spend GROUP BY ALL),
l AS (SELECT strftime(lead_date, '%Y-%m') AS month, country, channel, count(*) AS leads FROM stg_leads GROUP BY ALL),
t AS (SELECT month, country, channel, count(*) AS trials, sum(activated::INT) AS activated, sum(paid::INT) AS paid
      FROM trial_facts GROUP BY ALL)
SELECT month, country, channel, coalesce(v.visits, 0) AS visits, coalesce(l.leads, 0) AS leads,
       coalesce(t.trials, 0) AS trials, coalesce(t.activated, 0) AS activated, coalesce(t.paid, 0) AS paid,
       round(coalesce(v.spend, 0), 2) AS spend
FROM v FULL JOIN l USING (month, country, channel) FULL JOIN t USING (month, country, channel)
ORDER BY ALL;

CREATE OR REPLACE TABLE out_trials_segment_monthly AS
SELECT month, country, segment, count(*) AS trials, sum((channel = 'organic')::INT) AS organic_trials,
       sum(activated::INT) AS activated, sum(paid::INT) AS paid, bool_and(complete) AS complete
FROM trial_facts GROUP BY ALL ORDER BY ALL;

-- E1 rule: German trials per working day >= 3x the H1-2024 baseline
CREATE OR REPLACE TABLE out_demand_vs_trials AS
WITH de AS (
  SELECT month, count(*) AS de_trials,
         count(*) FILTER (WHERE segment = '0-9' AND channel = 'organic') AS de_micro_organic,
         count(*) FILTER (WHERE segment = '0-9') AS de_micro
  FROM trial_facts WHERE country = 'DE' GROUP BY 1),
x AS (
  SELECT de.*, w.working_days, de.de_trials / w.working_days AS per_wd, p.views AS pageviews
  FROM de JOIN pub_working_days w ON w.country = 'DE' AND w.month = de.month
  JOIN pub_pageviews p ON p.month = de.month),
b AS (SELECT avg(per_wd) AS base_per_wd, avg(pageviews) AS base_views FROM x WHERE month BETWEEN '2024-01' AND '2024-06')
SELECT x.month, x.de_trials, x.de_micro, x.de_micro_organic, x.working_days, round(x.per_wd, 2) AS trials_per_wd,
       round(x.per_wd / b.base_per_wd, 2) AS ratio_to_baseline, x.pageviews,
       round(x.pageviews / b.base_views, 2) AS pageview_index,
       round(x.de_micro_organic / x.de_trials, 3) AS micro_organic_share,
       x.per_wd / b.base_per_wd >= 3 AS wave_flag
FROM x, b ORDER BY x.month;

CREATE OR REPLACE TABLE out_trials_pageviews_corr AS
WITH s AS (
  SELECT t.month, t.segment, count(*) AS trials,
         count(*) FILTER (WHERE channel = 'organic') AS organic
  FROM trial_facts t WHERE country = 'DE' GROUP BY ALL)
SELECT 'all' AS segment, round(corr(d.de_trials, d.pageviews), 3) AS corr_trials_pageviews,
       round(corr(d.de_micro_organic, d.pageviews), 3) AS corr_organic_pageviews
FROM out_demand_vs_trials d
UNION ALL
SELECT s.segment, round(corr(s.trials, p.views), 3), round(corr(s.organic, p.views), 3)
FROM s JOIN pub_pageviews p USING (month) GROUP BY s.segment
ORDER BY 1;

-- where the extra trials of the wave came from (wave months vs H1-2024 monthly average, Germany)
CREATE OR REPLACE TABLE out_wave_composition AS
WITH m AS (
  SELECT month, segment, channel = 'organic' AS organic, count(*) AS trials
  FROM trial_facts WHERE country = 'DE' GROUP BY ALL),
base AS (SELECT segment, organic, sum(trials) / 6.0 AS base FROM m WHERE month BETWEEN '2024-01' AND '2024-06' GROUP BY ALL),
wave AS (SELECT segment, organic, sum(trials) / 5.0 AS wave FROM m WHERE month BETWEEN '2024-09' AND '2025-01' GROUP BY ALL)
SELECT segment, organic, round(base, 1) AS base_per_month, round(wave, 1) AS wave_per_month,
       round(wave - base, 1) AS extra_per_month,
       round((wave - base) / sum(wave - base) OVER (), 3) AS share_of_extra
FROM base JOIN wave USING (segment, organic) ORDER BY extra_per_month DESC;
