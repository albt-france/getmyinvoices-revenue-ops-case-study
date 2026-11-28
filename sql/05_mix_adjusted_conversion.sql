-- 05_mix_adjusted_conversion.sql : raw vs mix-adjusted trial-to-paid conversion (direct standardisation on
-- the 2024 segment mix), by quarter and month, with year-on-year changes. E2 (Simpson's paradox).
CREATE OR REPLACE TABLE out_conversion_segment_quarterly AS
WITH q AS (
  SELECT quarter, segment, count(*) AS trials, sum(paid::INT) AS paid
  FROM trial_facts WHERE complete GROUP BY ALL),
x AS (
  SELECT q.*, paid / trials AS conv, trials / sum(trials) OVER (PARTITION BY quarter) AS share,
         strftime(strptime(left(quarter, 4), '%Y') - INTERVAL 1 YEAR, '%Y') || right(quarter, 2) AS quarter_ly
  FROM q)
SELECT x.quarter, x.segment, x.trials, x.paid, round(x.conv, 4) AS conv, round(x.share, 4) AS share,
       round(100 * (x.conv - ly.conv), 2) AS yoy_pts,
       round(100 * sqrt(x.conv * (1 - x.conv) / x.trials + ly.conv * (1 - ly.conv) / ly.trials), 2) AS yoy_se_pts
FROM x LEFT JOIN x ly ON ly.quarter = x.quarter_ly AND ly.segment = x.segment
ORDER BY x.quarter, x.segment;

CREATE OR REPLACE TABLE std_mix_2024 AS
SELECT segment, count(*) / sum(count(*)) OVER () AS w
FROM trial_facts WHERE trial_start < DATE '2025-01-01' GROUP BY 1;

CREATE OR REPLACE TABLE out_conversion_quarterly AS
WITH q AS (
  SELECT s.quarter, sum(s.paid) / sum(s.trials) AS raw_conv, sum(s.conv * w.w) AS adj_conv,
         sum(s.trials) AS trials, sum(s.paid) AS paid,
         sum(CASE WHEN s.segment = '0-9' THEN s.share END) AS micro_share
  FROM out_conversion_segment_quarterly s JOIN std_mix_2024 w USING (segment) GROUP BY 1
  HAVING count(*) = 4 AND s.quarter <= '2026Q3'),
x AS (SELECT q.*, strftime(strptime(left(quarter, 4), '%Y') - INTERVAL 1 YEAR, '%Y') || right(quarter, 2) AS quarter_ly FROM q),
seg AS (SELECT quarter, min(yoy_pts + 1.96 * yoy_se_pts) AS min_seg_upper, min(yoy_pts) AS min_seg_yoy
        FROM out_conversion_segment_quarterly GROUP BY 1)
SELECT x.quarter, x.trials, x.paid, round(x.raw_conv, 4) AS raw_conv, round(x.adj_conv, 4) AS adj_conv,
       round(x.micro_share, 4) AS micro_share,
       round(100 * (x.raw_conv - ly.raw_conv), 2) AS yoy_raw_pts,
       round(100 * (x.adj_conv - ly.adj_conv), 2) AS yoy_adj_pts,
       seg.min_seg_yoy AS min_segment_yoy_pts,
       -- Simpson flag: the headline falls by >= 4.5 pts but the mix-adjusted rate does not fall
       -- and no segment falls significantly
       coalesce(100 * (x.raw_conv - ly.raw_conv) <= -4.5 AND 100 * (x.adj_conv - ly.adj_conv) >= -0.5
                AND seg.min_seg_upper >= 0, false) AS simpson_flag
FROM x LEFT JOIN x ly ON ly.quarter = x.quarter_ly LEFT JOIN seg ON seg.quarter = x.quarter
ORDER BY x.quarter;

CREATE OR REPLACE TABLE out_conversion_monthly AS
WITH m AS (
  SELECT month, segment, count(*) AS trials, sum(paid::INT) AS paid FROM trial_facts WHERE complete GROUP BY ALL)
SELECT m.month, sum(m.trials) AS trials, round(sum(m.paid) / sum(m.trials), 4) AS raw_conv,
       round(sum(m.paid / m.trials * w.w), 4) AS adj_conv,
       round(sum(CASE WHEN m.segment = '0-9' THEN m.trials END) / sum(m.trials), 4) AS micro_share
FROM m JOIN std_mix_2024 w USING (segment) GROUP BY 1 ORDER BY 1;
