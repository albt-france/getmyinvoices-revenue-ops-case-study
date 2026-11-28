# Metric dictionary

One definition per metric, shared by marketing, sales, customer success, product and finance (missions M2, M16).
Every metric is implemented once in SQL (`sql/03_metric_layer.sql` unless stated) and read by the dashboard, the PDF
and the notebook. Values quoted below come from the **simulated account base (SIMULATED, fictional scale)**, not from
GetMyInvoices.

Conventions: months are calendar months (`YYYY-MM`); MRR is **net of VAT** and measured at month end; a trial cohort is
the month the trial **started**; billing is the source of truth for "paid" (the CRM flag is only a cross-check).

| # | Metric | Definition | SQL (column / table) | Source system | Owner (role) | Pitfalls |
|---|---|---|---|---|---|---|
| 1 | Visits | Clicks from all acquisition channels in the month | `sum(clicks)` from `stg_spend` → `out_kpi_monthly.visits` | Marketing spend export | Marketing ops | Not a denominator for conversion (see D1 in `legacy_report_review.md`) |
| 2 | Leads | De-duplicated CRM leads created in the month, country mapped to ISO-2 | `count(*)` from `stg_leads` → `leads` | CRM | Marketing ops | Raw export has duplicate `lead_id`s and codes such as "GER" / "Deutschland" (DQ01, DQ02) |
| 3 | Trials | Trials started in the month (14-day trial) | `count(*)` from `trial_facts` by `month` → `trials` | CRM trials | Sales ops | Count by start month, never by end month |
| 4 | Activation rate | Share of trials with **≥ 3 portals connected in the first 7 days** | `sum(activated::INT) / trials` → `activation_rate` | Product usage (week 0) | Product | A strong correlate of conversion, but partly a size effect (E5); only the A/B shows the causal share |
| 5 | Trial-to-paid conversion | Trials whose first paid subscription starts between trial start and **trial end + 10 days**, divided by trials started (same cohort) | `paid / trials` when `cohort_complete` → `trial_to_paid` | Billing + CRM | RevOps | Only for complete cohorts (trial end + 10 days ≤ data end); never paid / visits |
| 6 | Mix-adjusted conversion | Trial-to-paid recomputed with the **2024 segment mix** held constant (direct standardisation) | `sql/05_mix_adjusted_conversion.sql` → `out_conversion_quarterly.adj_conv` | Derived | RevOps | Report it next to the raw rate whenever the segment mix moves (E2, Simpson effect) |
| 7 | MRR (net) | Sum of active subscriptions' monthly value at month end, net of VAT; annual plans = annual price / 12 (0.95 × list price) | `sum(mrr)` from `acct_mrr` → `mrr` | Billing (reconciled) | Finance | The billing export since 2025-09 books new annual plans at the annual amount (E3); reconcile to invoices (`sql/07`) |
| 8 | New MRR | MRR of accounts with no MRR the previous month | `mrr_moves.move = 'new'` → `new_mrr` | Billing | Finance | Volatile (heavy-tailed plans); compare **per working day** before alerting (F1) |
| 9 | Expansion / contraction MRR | MRR increase / decrease of accounts active in both months | `move IN ('expansion', 'contraction')` | Billing | Customer success | Plan changes take effect on the billing anniversary |
| 10 | Revenue churn rate | Churned MRR / MRR at the start of the month | `churned_mrr / start_mrr` → `revenue_churn_rate` | Billing | Finance | Not the same as logo churn; the legacy report mixed them (D3) |
| 11 | Logo churn rate | Accounts lost / accounts active at the start of the month | `churned_accounts / start_accounts` → `logo_churn_rate` | Billing | Customer success | Over-weights small accounts; show next to revenue churn |
| 12 | NRR (12 months) | MRR today of the accounts active 12 months ago / their MRR then (expansion included) | `sql/08_cohort_retention.sql` → `out_nrr_grr.nrr` | Billing | Customer success | Base = accounts active 12 months earlier, new accounts excluded |
| 13 | GRR (12 months) | Same base, each account capped at its starting MRR (no expansion credit) | `least(mrr_now, mrr_base)` → `out_nrr_grr.grr` | Billing | Customer success | Never above 100 % |
| 14 | CAC | Marketing spend / new paying accounts, same month (or same launch window by country) | `spend / new_accounts` → `cac`; by country and channel in `sql/12_cac_payback.sql` | Marketing spend + billing | Marketing ops / finance | Includes partner commissions; small cohorts (IT: 5 accounts) are not readable |
| 15 | CAC payback (months) | CAC / (new-account ARPA × 80 % gross margin) | `spend / new_accounts / (arpa_new × 0.80)` → `payback_months` | Derived | Finance | The 80 % gross margin is an **assumption** (`assumptions.md`) |

Reference values (simulated): trial-to-paid 11.6 % in Q1 2025 vs 17.5 % in Q1 2024, +0.1 pts at constant mix
(`key_numbers.json`); MRR €1,222,003 reconciled vs €1,556,319 reported in Oct 2026; NRR 90.0 % and GRR 83.6 % in Oct 2026;
CAC €898 in Germany vs €2,726 in Spain (Apr-Oct 2026).

Data-quality checks attached to these metrics are listed in `sql/02_dq_checks.sql` and run monthly by
`src/dq_monitor.py` (status in `outputs/dq_status.json`).
