-- 11_experiment_readout.sql : E6. A/B test of the "guided portal setup" e-mail (2026-03-02 -> 2026-05-31),
-- 50/50 at trial start. Difference in proportions with 95 % CI, by segment group; sample-ratio-mismatch check;
-- effect on activation and the implied (Wald) effect of one extra activated trial on conversion.
CREATE OR REPLACE TABLE out_experiment_readout AS
WITH t AS (
  SELECT CASE WHEN segment IN ('0-9', '10-49') THEN '0-49' ELSE '50+' END AS grp, segment, variant, activated, paid
  FROM trial_facts WHERE variant IN ('control', 'guided_setup') AND complete),
g AS (
  SELECT grp AS slice, variant, count(*) AS n, avg(paid::INT) AS conv, avg(activated::INT) AS act FROM t GROUP BY ALL
  UNION ALL
  SELECT segment, variant, count(*), avg(paid::INT), avg(activated::INT) FROM t GROUP BY ALL
  UNION ALL
  SELECT 'all', variant, count(*), avg(paid::INT), avg(activated::INT) FROM t GROUP BY ALL),
p AS (
  SELECT c.slice, c.n AS n_control, b.n AS n_treatment, c.conv AS conv_control, b.conv AS conv_treatment,
         b.conv - c.conv AS diff, sqrt(c.conv * (1 - c.conv) / c.n + b.conv * (1 - b.conv) / b.n) AS se,
         b.act - c.act AS act_diff
  FROM g c JOIN g b ON b.slice = c.slice AND c.variant = 'control' AND b.variant = 'guided_setup')
SELECT slice, n_control, n_treatment, round(conv_control, 4) AS conv_control, round(conv_treatment, 4) AS conv_treatment,
       round(100 * diff, 2) AS diff_pts, round(100 * (diff - 1.96 * se), 2) AS ci_low_pts,
       round(100 * (diff + 1.96 * se), 2) AS ci_high_pts, round(diff / se, 2) AS z,
       round(100 * act_diff, 2) AS activation_diff_pts,
       CASE WHEN act_diff > 0.05 THEN round(100 * diff / act_diff, 1) END AS wald_pts_per_activation,
       (diff - 1.96 * se > 0) AS significant_positive, (diff - 1.96 * se <= 0 AND diff + 1.96 * se >= 0) AS ci_includes_zero
FROM p ORDER BY CASE slice WHEN 'all' THEN 0 WHEN '0-49' THEN 1 WHEN '50+' THEN 2 ELSE 3 END, slice;

CREATE OR REPLACE TABLE out_experiment_srm AS
WITH c AS (
  SELECT count(*) FILTER (WHERE variant = 'control') AS n_control,
         count(*) FILTER (WHERE variant = 'guided_setup') AS n_treatment
  FROM trial_facts WHERE variant IN ('control', 'guided_setup'))
SELECT n_control, n_treatment, round(n_treatment / (n_control + n_treatment), 4) AS treatment_share,
       round(power(n_control - (n_control + n_treatment) / 2, 2) / ((n_control + n_treatment) / 2) * 2, 3) AS chi2,
       power(n_control - (n_control + n_treatment) / 2, 2) / ((n_control + n_treatment) / 2) * 2 < 6.635 AS srm_ok
FROM c;
