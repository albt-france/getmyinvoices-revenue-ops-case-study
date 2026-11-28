-- 02_dq_checks.sql : one row per data-quality check, measured on the RAW export and after the documented fix
-- applied in 01_staging (dedup, country mapping, annual MRR / 12). src/dq_monitor.py re-runs 01, 02 and 07
-- and exits non-zero when a critical check fails.
CREATE OR REPLACE TABLE out_dq_checks AS
WITH c AS (
  SELECT 'DQ01' AS check_id, 'lead_id unique' AS check_name, 'warning' AS severity,
         (SELECT count(*) - count(DISTINCT lead_id) FROM raw_leads) AS n_bad_raw,
         (SELECT count(*) - count(DISTINCT lead_id) FROM stg_leads) AS n_bad_fixed
  UNION ALL SELECT 'DQ02', 'country codes are ISO-2 (DE, AT, NL, FR, ES, IT)', 'warning',
         (SELECT count(*) FROM raw_leads WHERE country_raw NOT IN ('DE', 'AT', 'NL', 'FR', 'ES', 'IT')),
         (SELECT count(*) FROM stg_leads WHERE country NOT IN ('DE', 'AT', 'NL', 'FR', 'ES', 'IT'))
  UNION ALL SELECT 'DQ03', 'invoice_id unique', 'critical',
         (SELECT count(*) - count(DISTINCT invoice_id) FROM raw_invoices),
         (SELECT count(*) - count(DISTINCT invoice_id) FROM stg_invoices)
  UNION ALL SELECT 'DQ04', 'subscription MRR matches the price grid (annual = 0.95 x list price)', 'critical',
         (SELECT count(*) FROM stg_subscriptions WHERE abs(mrr_reported - mrr_expected) >= 0.01),
         (SELECT count(*) FROM stg_subscriptions WHERE abs(mrr_net - mrr_expected) >= 0.01)
  UNION ALL SELECT 'DQ05', 'trial_end = trial_start + 14 days', 'warning',
         (SELECT count(*) FROM trial_facts WHERE trial_end - trial_start <> 14),
         (SELECT count(*) FROM trial_facts WHERE trial_end - trial_start <> 14)
  UNION ALL SELECT 'DQ06', 'CRM converted flag agrees with billing (info: billing is the source of truth)', 'info',
         (SELECT count(*) FROM trial_facts WHERE complete AND (crm_converted_flag = 1) <> paid),
         (SELECT count(*) FROM trial_facts WHERE complete AND (crm_converted_flag = 1) <> paid)
  UNION ALL SELECT 'DQ07', 'every subscription has an account in the CRM', 'critical',
         (SELECT count(*) FROM stg_subscriptions s ANTI JOIN stg_accounts a USING (account_id)),
         (SELECT count(*) FROM stg_subscriptions s ANTI JOIN stg_accounts a USING (account_id))
  UNION ALL SELECT 'DQ08', 'no negative invoice amounts', 'critical',
         (SELECT count(*) FROM raw_invoices WHERE amount_net < 0),
         (SELECT count(*) FROM stg_invoices WHERE amount_net < 0)
  UNION ALL SELECT 'DQ09', 'VAT = 19 % for DE, 0 (reverse charge) elsewhere', 'warning',
         (SELECT count(*) FROM stg_invoices i JOIN stg_accounts a USING (account_id)
          WHERE abs(i.vat - CASE WHEN a.country = 'DE' THEN round(i.amount_net * 0.19, 2) ELSE 0 END) > 0.01),
         (SELECT count(*) FROM stg_invoices i JOIN stg_accounts a USING (account_id)
          WHERE abs(i.vat - CASE WHEN a.country = 'DE' THEN round(i.amount_net * 0.19, 2) ELSE 0 END) > 0.01)
  UNION ALL SELECT 'DQ10', 'tickets dated on or before the export end (2026-10-31)', 'warning',
         (SELECT count(*) FROM stg_tickets WHERE ticket_date > DATE '2026-10-31'),
         (SELECT count(*) FROM stg_tickets WHERE ticket_date > DATE '2026-10-31'))
SELECT *, CASE WHEN n_bad_raw = 0 THEN 'pass' WHEN severity = 'info' THEN 'info' ELSE 'fail' END AS status_raw,
          CASE WHEN n_bad_fixed = 0 THEN 'pass' WHEN severity = 'info' THEN 'info' ELSE 'fail' END AS status_fixed
FROM c;
