# Review of the legacy monthly KPI report (M6)

Input: `legacy_kpi_report.csv`, the monthly KPI report used before this work (simulated, fictional scale).
Audit: `sql/03_metric_layer.sql` → `data/output/legacy_audit.csv` (month by month) and `data/output/legacy_defects.csv`
(summary). Each defect is measured against the definitions in `metric_dictionary.md`.

## Summary

| Defect | What the report does | Legacy value | Correct value | Error |
|---|---|---|---|---|
| D1 Inconsistent conversion | `conversion_rate` = paid / **visits** in the marketing tab, paid / **trials** in the sales tab | 0.53 % (marketing) vs 16.42 % (sales) | 16.16 % trial-to-paid (billing truth) | Two numbers with the same name, 31x apart |
| D2 MRR gross of VAT, from the raw export | MRR includes 19 % German VAT and, since Sep 2025, annual plans booked at 12x | €1,796,701 (Oct 2026) | €1,222,003 | +47.0 % in Oct 2026; +15.4 % to +16.0 % every month before Sep 2025 (VAT alone) |
| D3 "MRR churn" is logo churn | `churn_rate` labelled MRR churn but computed on accounts | 1.59 % per month (average) | 1.25 % revenue churn | Overstates revenue churn by about a quarter; hides that small accounts churn more |

Sources: D1 and D3 values from `legacy_defects.csv` (period averages); D2 from `legacy_audit.csv` (2026-10) and
`key_numbers.json` (`legacy_mrr_overstatement_oct_2026` = 47.0 %, `logo_churn_avg` = 1.59 %, `revenue_churn_avg` = 1.25 %).

## D1: one name, two definitions of conversion
- **Finding.** Marketing divides paid accounts by visits (0.53 %), sales divides by trials (16.42 %). Neither uses billing
  as the source of truth nor the trial cohort, so the sales figure also drifts from the correct 16.16 %.
- **Fix.** One metric, *trial-to-paid*: paid (first subscription between trial start and trial end + 10 days) / trials
  started, by trial-start cohort, complete cohorts only. Visit-to-trial stays a separate, explicitly named metric.

## D2: MRR gross of VAT and taken from the raw billing export
- **Finding.** In Oct 2026 the report shows €1,796,701. Of the €574,698 gap to the reconciled €1,222,003, €240,382 is
  German VAT and €334,316 comes from the new billing export (annual plans created since 2025-09-01 booked at the annual
  amount, plus 1,992 duplicated invoice ids). Before Sep 2025 the error was VAT only (+15.4 % to +16.0 %); from Sep 2025
  it grows every month as new annual plans are added (`mrr_reconciliation.csv`: reported vs invoice gap 2.9 % in
  Sep 2025, 27.4 % in Oct 2026).
- **Fix.** MRR net of VAT from reconciled subscriptions (annual MRR = annual price / 12), cross-checked every month
  against invoices by `src/dq_monitor.py` (critical checks DQ03, DQ04, DQ11).

## D3: logo churn presented as MRR churn
- **Finding.** The column labelled MRR churn is accounts lost / accounts at start: 1.59 % on average vs 1.25 % revenue
  churn. Because micro accounts (lower plans) churn more, the logo rate is higher than the revenue rate.
- **Fix.** Report both, with their names: logo churn (accounts) and revenue churn (churned MRR / start MRR), plus
  12-month NRR (90.0 %) and GRR (83.6 %) in Oct 2026.

## Gaps (missing from the legacy report)
- No mix-adjusted conversion: the Q1-2025 drop (-5.9 pts raw, +0.1 pts at constant mix) could not be explained.
- No reconciliation between billing, subscriptions and CRM (the CRM "converted" flag disagrees with billing on 0.85 %
  of complete trials: 496 won but never billed, 116 billed but not flagged; `crm_reconciliation.csv`).
- No working-day normalisation, so calendar dips trigger false alarms (F1).
- No CAC or payback by country, so the Spain launch economics were invisible (E8).
