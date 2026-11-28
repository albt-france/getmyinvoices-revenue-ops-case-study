-- 12_cac_payback.sql : E8. CAC = marketing spend / new paying accounts; payback (months) = CAC /
-- (new-account ARPA x 80 % gross margin, an assumption). By country and month, by channel, and for the
-- Spanish launch window (2026-04 -> 2026-10) against Germany over the same months.
CREATE OR REPLACE TABLE new_accounts AS
SELECT m.month, m.account_id, m.country, m.segment, m.cur AS new_mrr, t.channel
FROM mrr_moves m LEFT JOIN trial_facts t USING (account_id) WHERE m.move = 'new';

CREATE OR REPLACE TABLE out_cac_country_monthly AS
WITH s AS (SELECT month, country, sum(spend_eur) AS spend FROM stg_spend GROUP BY ALL),
n AS (SELECT month, country, count(*) AS new_accounts, sum(new_mrr) AS new_mrr FROM new_accounts
      WHERE channel IS NOT NULL GROUP BY ALL)
SELECT s.month, s.country, round(s.spend, 2) AS spend, n.new_accounts, round(n.new_mrr, 2) AS new_mrr,
       round(s.spend / n.new_accounts, 2) AS cac, round(n.new_mrr / n.new_accounts, 2) AS arpa,
       round(s.spend / n.new_mrr / 0.80, 1) AS payback_months
FROM s LEFT JOIN n USING (month, country) ORDER BY ALL;

CREATE OR REPLACE TABLE out_cac_launch AS
WITH s AS (SELECT country, sum(spend_eur) AS spend FROM stg_spend WHERE month BETWEEN '2026-04' AND '2026-10' GROUP BY 1),
n AS (SELECT country, count(*) AS new_accounts, sum(new_mrr) AS new_mrr FROM new_accounts
      WHERE channel IS NOT NULL AND month BETWEEN '2026-04' AND '2026-10' GROUP BY 1)
SELECT country, round(spend, 2) AS spend, new_accounts, round(new_mrr / new_accounts, 2) AS arpa,
       round(spend / new_accounts, 2) AS cac, round(spend / new_mrr / 0.80, 1) AS payback_months
FROM s JOIN n USING (country) ORDER BY spend DESC;

CREATE OR REPLACE TABLE out_cac_channel AS
WITH s AS (SELECT country, channel, sum(spend_eur) AS spend FROM stg_spend WHERE month BETWEEN '2026-04' AND '2026-10' GROUP BY ALL),
n AS (SELECT country, channel, count(*) AS new_accounts, sum(new_mrr) AS new_mrr FROM new_accounts
      WHERE month BETWEEN '2026-04' AND '2026-10' AND channel IS NOT NULL GROUP BY ALL)
SELECT country, channel, round(spend, 2) AS spend, coalesce(new_accounts, 0) AS new_accounts,
       round(spend / new_accounts, 2) AS cac, round(spend / new_mrr / 0.80, 1) AS payback_months
FROM s LEFT JOIN n USING (country, channel) ORDER BY ALL;

CREATE OR REPLACE TABLE out_e8_summary AS
SELECT es.cac AS cac_es, de.cac AS cac_de, round(es.cac / de.cac, 2) AS cac_ratio_es_de,
       es.payback_months AS payback_es, de.payback_months AS payback_de, es.arpa AS arpa_es, de.arpa AS arpa_de
FROM out_cac_launch es, out_cac_launch de WHERE es.country = 'ES' AND de.country = 'DE';
