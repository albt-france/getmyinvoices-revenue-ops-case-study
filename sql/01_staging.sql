-- 01_staging.sql : typed, de-duplicated staging tables built from the simulated exports (data/raw/sim/)
-- and the public tables (data/public/). Country codes are normalised here ('GER', 'Deutschland' -> DE).
CREATE OR REPLACE TABLE raw_leads AS SELECT * FROM read_csv('data/raw/sim/crm_leads.csv', header = true);
CREATE OR REPLACE TABLE raw_invoices AS SELECT * FROM read_csv('data/raw/sim/billing_invoices.csv', header = true);
CREATE OR REPLACE TABLE raw_subscriptions AS SELECT * FROM read_csv('data/raw/sim/subscriptions.csv', header = true);
CREATE OR REPLACE TABLE raw_legacy_report AS SELECT * FROM read_csv('data/raw/sim/legacy_kpi_report.csv', header = true);

CREATE OR REPLACE TABLE plan_grid AS
SELECT * FROM (VALUES ('Essential', 19.0, 1), ('Small', 39.0, 2), ('Standard', 59.0, 3),
                      ('Professional', 99.0, 4), ('Advanced', 179.0, 5), ('Business', 499.0, 6))
         AS t(plan, list_price_eur, tier);

CREATE OR REPLACE TABLE months AS
SELECT strftime(m, '%Y-%m') AS month, m::DATE AS month_start, (m + INTERVAL 1 MONTH - INTERVAL 1 DAY)::DATE AS month_end
FROM range(TIMESTAMP '2024-01-01', TIMESTAMP '2026-11-01', INTERVAL 1 MONTH) t(m);

CREATE OR REPLACE TABLE stg_leads AS
WITH typed AS (
  SELECT lead_id, lead_date::DATE AS lead_date, country_raw,
         CASE upper(trim(country_raw))
              WHEN 'GER' THEN 'DE' WHEN 'DEUTSCHLAND' THEN 'DE' WHEN 'GERMANY' THEN 'DE'
              WHEN 'ÖSTERREICH' THEN 'AT' WHEN 'AUSTRIA' THEN 'AT' WHEN 'ESPAÑA' THEN 'ES' WHEN 'SPAIN' THEN 'ES'
              ELSE upper(trim(country_raw)) END AS country,
         channel, segment
  FROM raw_leads)
SELECT * FROM typed QUALIFY row_number() OVER (PARTITION BY lead_id ORDER BY lead_date, country_raw) = 1;

CREATE OR REPLACE TABLE stg_accounts AS
SELECT account_id, created_date::DATE AS created_date, country, segment
FROM read_csv('data/raw/sim/crm_accounts.csv', header = true);

-- the fix for E3: an annual subscription whose MRR equals 12 x the expected monthly value is divided by 12
CREATE OR REPLACE TABLE stg_subscriptions AS
WITH s AS (
  SELECT s.*, g.tier,
         round(g.list_price_eur * CASE WHEN s.billing_period = 'annual' THEN 0.95 ELSE 1 END, 2) AS mrr_expected
  FROM raw_subscriptions s JOIN plan_grid g USING (plan))
SELECT subscription_id, account_id, plan, tier, billing_period, start_date::DATE AS start_date,
       end_date::DATE AS end_date, mrr_net AS mrr_reported, mrr_expected,
       CASE WHEN billing_period = 'annual' AND abs(mrr_net / 12 - mrr_expected) < 0.05 THEN mrr_expected
            ELSE mrr_net END AS mrr_net
FROM s;

CREATE OR REPLACE TABLE stg_invoices AS
SELECT invoice_id, account_id, invoice_date::DATE AS invoice_date, plan, billing_period, amount_net, vat
FROM raw_invoices
QUALIFY row_number() OVER (PARTITION BY invoice_id ORDER BY invoice_date) = 1;

CREATE OR REPLACE TABLE stg_product AS
SELECT account_id, week_start::DATE AS week_start, portals_connected, invoices_retrieved, onboarding_variant
FROM read_csv('data/raw/sim/product_weekly.csv', header = true);

CREATE OR REPLACE TABLE stg_tickets AS
SELECT ticket_id, account_id, ticket_date::DATE AS ticket_date, category, portal_id
FROM read_csv('data/raw/sim/support_tickets.csv', header = true, types = {'portal_id': 'VARCHAR'});

CREATE OR REPLACE TABLE stg_churn AS
SELECT account_id, churn_date::DATE AS churn_date, reason FROM read_csv('data/raw/sim/churn_events.csv', header = true);

CREATE OR REPLACE TABLE stg_connections AS
SELECT account_id, portal_id, connected_on::DATE AS connected_on
FROM read_csv('data/raw/sim/portal_connections.csv', header = true);

CREATE OR REPLACE TABLE stg_spend AS
SELECT spend_date::DATE AS spend_date, strftime(spend_date::DATE, '%Y-%m') AS month, country, channel, spend_eur, clicks
FROM read_csv('data/raw/sim/marketing_spend.csv', header = true);

CREATE OR REPLACE TABLE pub_working_days AS SELECT * FROM read_csv('data/public/working_days.csv', header = true);
CREATE OR REPLACE TABLE pub_pageviews AS SELECT * FROM read_csv('data/public/pageviews_erechnung.csv', header = true);
CREATE OR REPLACE TABLE pub_einvoicing AS SELECT * FROM read_csv('data/public/eurostat_einvoicing.csv', header = true);
CREATE OR REPLACE TABLE pub_enterprises AS SELECT * FROM read_csv('data/public/eurostat_enterprises.csv', header = true);

-- trial facts: one row per trial; "paid" = a subscription starts between trial start and trial end + 10 days
-- (billing truth, not the CRM flag); "activated" = >= 3 portals connected in the first 7 days (week 0)
CREATE OR REPLACE TABLE trial_facts AS
WITH t AS (
  SELECT trial_id, account_id, lead_id, trial_start::DATE AS trial_start, trial_end::DATE AS trial_end, converted_flag
  FROM read_csv('data/raw/sim/crm_trials.csv', header = true)),
first_sub AS (SELECT account_id, min(start_date) AS paid_date FROM stg_subscriptions GROUP BY 1),
w0 AS (SELECT p.account_id, p.portals_connected, p.onboarding_variant
       FROM stg_product p JOIN t ON t.account_id = p.account_id AND p.week_start = t.trial_start)
SELECT t.trial_id, t.account_id, t.trial_start, t.trial_end, strftime(t.trial_start, '%Y-%m') AS month,
       strftime(t.trial_start, '%Y') || 'Q' || quarter(t.trial_start) AS quarter,
       a.country, a.segment, l.channel, t.converted_flag AS crm_converted_flag,
       coalesce(w0.portals_connected, 0) AS portals_w0, coalesce(w0.portals_connected, 0) >= 3 AS activated,
       coalesce(w0.onboarding_variant, 'none') AS variant,
       coalesce(f.paid_date BETWEEN t.trial_start AND t.trial_end + 10, false) AS paid,
       CASE WHEN f.paid_date BETWEEN t.trial_start AND t.trial_end + 10 THEN f.paid_date END AS paid_date,
       (t.trial_end + 10 <= DATE '2026-10-31') AS complete
FROM t JOIN stg_accounts a USING (account_id)
LEFT JOIN stg_leads l USING (lead_id)
LEFT JOIN first_sub f USING (account_id)
LEFT JOIN w0 USING (account_id);
