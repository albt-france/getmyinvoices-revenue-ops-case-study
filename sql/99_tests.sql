-- 99_tests.sql : automated checks. src/run_sql.py fails if any test returns passed = false.
-- K = keys, Q = data quality and consistency, R = public figures, L = legacy-report defects,
-- E1..E8 = the 8 simulated events (each must be FOUND by a rule, with its date or entity; src/compare_truth.py
-- compares them with data/_hidden_truth.csv), F1 = the false signal is NOT escalated, P = small groups.
CREATE OR REPLACE TABLE tests AS
SELECT 'K01 lead_id unique after staging' AS test, count(*) = count(DISTINCT lead_id) AS passed,
       count(*) || ' leads' AS detail FROM stg_leads
UNION ALL SELECT 'K02 trial_id unique', count(*) = count(DISTINCT trial_id), count(*) || ' trials' FROM trial_facts
UNION ALL SELECT 'K03 invoice_id unique after dedup', count(*) = count(DISTINCT invoice_id), count(*) || ' invoices'
FROM stg_invoices
UNION ALL SELECT 'K04 subscription_id unique', count(*) = count(DISTINCT subscription_id), count(*) || ' rows'
FROM stg_subscriptions
UNION ALL SELECT 'K05 account_id unique in CRM accounts', count(*) = count(DISTINCT account_id), count(*) || ' accounts'
FROM stg_accounts
UNION ALL SELECT 'K06 every CRM trial kept in trial_facts',
       (SELECT count(*) FROM trial_facts) = (SELECT count(*) FROM read_csv('data/raw/sim/crm_trials.csv', header = true)),
       (SELECT count(*) FROM trial_facts) || ' trials'
UNION ALL SELECT 'Q01 lead countries normalised to 6 ISO codes', count(DISTINCT country) = 6,
       string_agg(DISTINCT country, ',') FROM stg_leads
UNION ALL SELECT 'Q02 reconciled subscription MRR = invoice MRR (max gap < 0.1 %)',
       max(abs(gap_fixed_vs_invoices)) < 0.001, 'max gap ' || max(abs(gap_fixed_vs_invoices)) FROM out_mrr_reconciliation
UNION ALL SELECT 'Q03 MRR bridge balances every month', max(abs(bridge_diff)) < 1,
       'max diff ' || max(abs(bridge_diff)) FROM out_mrr_bridge
UNION ALL SELECT 'Q04 funnel is monotone (visits >= leads >= trials >= activated >= paid)',
       bool_and(visits >= leads AND leads >= trials AND trials >= activated AND activated >= paid),
       count(*) || ' months' FROM out_kpi_monthly
UNION ALL SELECT 'Q05 rates between 0 and 1', bool_and(activation_rate BETWEEN 0 AND 1 AND
       coalesce(trial_to_paid, 0) BETWEEN 0 AND 1 AND logo_churn_rate BETWEEN 0 AND 1), 'activation, conversion, churn'
FROM out_kpi_monthly WHERE month >= '2024-02'
UNION ALL SELECT 'Q06 working-day table complete (36 months x 6 countries)', count(*) = 216, count(*) || ' rows'
FROM pub_working_days
UNION ALL SELECT 'Q07 product usage never negative', min(least(portals_connected, invoices_retrieved)) >= 0,
       count(*) || ' rows' FROM stg_product
UNION ALL SELECT 'Q08 every paid trial has an invoice on its paid date',
       count(*) FILTER (WHERE i.invoice_id IS NULL) = 0, count(*) FILTER (WHERE i.invoice_id IS NULL) || ' missing'
FROM trial_facts t LEFT JOIN stg_invoices i ON i.account_id = t.account_id AND i.invoice_date = t.paid_date WHERE t.paid
UNION ALL SELECT 'Q09 every data-quality check passes after the documented fixes',
       bool_and(status_fixed IN ('pass', 'info')), string_agg(check_id || ':' || status_fixed, ' ')
FROM out_dq_checks
UNION ALL SELECT 'Q10 critical checks fail on the raw export (DQ03 duplicates, DQ04 annual MRR)',
       count(*) FILTER (WHERE severity = 'critical' AND status_raw = 'fail') = 2,
       string_agg(check_id, ',') FILTER (WHERE severity = 'critical' AND status_raw = 'fail') FROM out_dq_checks
UNION ALL SELECT 'Q11 NRR and GRR plausible (0.7-1.2, GRR <= NRR)',
       bool_and(nrr BETWEEN 0.7 AND 1.2 AND grr <= nrr), 'last NRR ' || last(nrr ORDER BY month)
FROM out_nrr_grr WHERE month >= '2025-01'
UNION ALL SELECT 'Q12 cohort retention is 100 % in month 0', bool_and(account_retention = 1), count(*) || ' cohorts'
FROM out_cohort_retention WHERE months_since = 0
UNION ALL SELECT 'R01 Eurostat: DE firms sending automatable e-invoices 2023 = 24.41 %', max(value) = 24.41,
       max(value)::VARCHAR FROM pub_einvoicing WHERE geo = 'DE' AND year = 2023 AND indic_is = 'E_INV4S_AP' AND size_emp = 'GE10'
UNION ALL SELECT 'R02 Eurostat: DE firms sending paper invoices 2023 = 90.12 %', max(value) = 90.12,
       max(value)::VARCHAR FROM pub_einvoicing WHERE geo = 'DE' AND year = 2023 AND indic_is = 'E_INV4S_PMP' AND size_emp = 'GE10'
UNION ALL SELECT 'R03 Eurostat: DE enterprises 2024 = 3,236,281', max(value) = 3236281, max(value)::VARCHAR
FROM pub_enterprises WHERE geo = 'DE' AND year = 2024 AND size_emp = 'TOTAL'
UNION ALL SELECT 'R04 Wikipedia E-Rechnung pageviews peak = 547 in 2025-01', max(views) = 547 AND arg_max(month, views) = '2025-01',
       arg_max(month, views) FROM pub_pageviews
UNION ALL SELECT 'R05 UStG s14 / s27 Abs. 38 facts found in the official text', bool_and(found), count(*) || ' facts'
FROM read_csv('data/public/ustg_facts.csv', header = true)
UNION ALL SELECT 'L01 legacy conversion_rate has two definitions (marketing vs sales differ > 10x)',
       avg(legacy_conv_sales) / avg(legacy_conv_marketing) > 10,
       round(avg(legacy_conv_marketing), 4) || ' vs ' || round(avg(legacy_conv_sales), 4) FROM out_legacy_audit
UNION ALL SELECT 'L02 legacy MRR is gross of VAT (> 10 % above net before Sep 2025) and inflated after',
       min(legacy_mrr_overstatement) FILTER (WHERE month < '2025-09') > 0.10
       AND max(legacy_mrr_overstatement) FILTER (WHERE month = '2026-10') > 0.30,
       'pre ' || round(avg(legacy_mrr_overstatement) FILTER (WHERE month < '2025-09'), 3) || ', Oct-26 '
       || max(legacy_mrr_overstatement) FILTER (WHERE month = '2026-10') FROM out_legacy_audit
UNION ALL SELECT 'L03 legacy "MRR churn" equals logo churn and exceeds revenue churn',
       max(abs(legacy_churn - logo_churn_rate)) < 0.0005 AND avg(legacy_churn) > avg(revenue_churn_rate),
       round(avg(legacy_churn), 4) || ' vs revenue ' || round(avg(revenue_churn_rate), 4)
FROM out_legacy_audit WHERE month >= '2024-02'
UNION ALL SELECT 'E1 demand wave found: DE trials >= 3x baseline exactly 2024-09..2025-01, tracks pageviews',
       count(*) FILTER (WHERE wave_flag) = 5 AND min(month) FILTER (WHERE wave_flag) = '2024-09'
       AND max(month) FILTER (WHERE wave_flag) = '2025-01'
       AND (SELECT corr_organic_pageviews FROM out_trials_pageviews_corr WHERE segment = '0-9') > 0.9
       AND (SELECT sum(share_of_extra) FROM out_wave_composition WHERE segment = '0-9' AND organic) > 0.5,
       'flagged ' || string_agg(month, ',' ORDER BY month) FILTER (WHERE wave_flag) FROM out_demand_vs_trials
UNION ALL SELECT 'E2 Simpson found: only 2025Q1 flagged (raw YoY <= -4.5 pts, mix-adjusted >= -0.5 pts)',
       count(*) FILTER (WHERE simpson_flag) = 1 AND max(quarter) FILTER (WHERE simpson_flag) = '2025Q1',
       'raw ' || max(yoy_raw_pts) FILTER (WHERE quarter = '2025Q1') || ' pts, adjusted '
       || max(yoy_adj_pts) FILTER (WHERE quarter = '2025Q1') || ' pts' FROM out_conversion_quarterly
UNION ALL SELECT 'E3 billing export defect found from 2025-09 (none before), gap closed by the fix',
       first_flag_month = '2025-09' AND flags_before_sep_2025 = 0 AND max_gap_after_fix < 0.001,
       'first ' || first_flag_month || ', Oct-26 overstatement ' || overstatement_oct_2026 FROM out_e3_summary
UNION ALL SELECT 'E4 leakage found: leaked feature dated after the snapshot, clean feature not',
       max(leak_flag::INT) FILTER (WHERE feature = 'last_cat_leaky') = 1
       AND max(leak_flag::INT) FILTER (WHERE feature = 'last_cat_asof') = 0
       AND max(single_flag_auc) FILTER (WHERE feature = 'last_cat_leaky') > 0.9,
       'single-flag AUC ' || max(single_flag_auc) FILTER (WHERE feature = 'last_cat_leaky') FROM out_leakage_check
UNION ALL SELECT 'E5 activation gap partly size: segment-adjusted gap = 50-80 % of the raw gap',
       adjusted_share_of_raw BETWEEN 0.5 AND 0.8 AND segment_adjusted_gap_pts > 0,
       raw_gap_pts || ' pts raw, ' || segment_adjusted_gap_pts || ' pts adjusted' FROM out_activation_gap
UNION ALL SELECT 'E6 A/B: +2.5 to +5.5 pts significant in 0-49, CI includes 0 in 50+, no SRM',
       max(significant_positive::INT) FILTER (WHERE slice = '0-49') = 1
       AND max(diff_pts) FILTER (WHERE slice = '0-49') BETWEEN 2.5 AND 5.5
       AND max(ci_includes_zero::INT) FILTER (WHERE slice = '50+') = 1
       AND (SELECT srm_ok FROM out_experiment_srm),
       '0-49 ' || max(diff_pts) FILTER (WHERE slice = '0-49') || ' pts [' || max(ci_low_pts) FILTER (WHERE slice = '0-49')
       || ', ' || max(ci_high_pts) FILTER (WHERE slice = '0-49') || ']' FROM out_experiment_readout
UNION ALL SELECT 'E7 P017 outage found (only alert, week of 2026-02-09): invoices <= -60 %, tickets >= 3x, churn >= 1.5x',
       alerted_portals = 'P017' AND first_alert_week = DATE '2026-02-09' AND exposed_inv_change <= -0.6
       AND ticket_ratio_vs_others >= 3 AND churn_ratio >= 1.5,
       'inv ' || exposed_inv_change || ', tickets x' || ticket_ratio_vs_others || ', churn x' || churn_ratio
FROM out_incident_summary
UNION ALL SELECT 'E8 Spain: CAC 2.3-4x Germany and payback > 24 months (worst of the established launches)',
       e.cac_ratio_es_de BETWEEN 2.3 AND 4 AND e.payback_es > 24
       AND e.payback_es > (SELECT max(payback_months) FROM out_cac_launch WHERE country IN ('DE', 'AT', 'NL', 'FR')),
       'CAC x' || e.cac_ratio_es_de || ', payback ' || e.payback_es || ' months' FROM out_e8_summary e
UNION ALL SELECT 'F1 false signal not escalated: Feb-2026 raw alert, per working day < 1 %, Feb-2025 also down',
       max(raw_alert::INT) FILTER (WHERE month = '2026-02') = 1 AND max(escalate::INT) FILTER (WHERE month = '2026-02') = 0
       AND max(abs(mom_per_wd)) FILTER (WHERE month = '2026-02') < 0.01 AND max(mom_raw) FILTER (WHERE month = '2025-02') < 0,
       'raw ' || max(mom_raw) FILTER (WHERE month = '2026-02') || ', per wd ' || max(mom_per_wd) FILTER (WHERE month = '2026-02')
FROM out_false_signal
UNION ALL SELECT 'P1 no published cohort cell under 5 accounts', min(retained_accounts) >= 5,
       'min ' || min(retained_accounts) FROM out_cohort_retention
;
