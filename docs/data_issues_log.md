# Data issues log

Issues found while extracting, combining and validating the data (M3), with the fix and where it is enforced.
Simulated exports: `data/raw/sim/` (re-created by `src/simulate_revops.py`); counts from `data/output/dq_checks.csv`,
`outputs/dq_status.json` and `data/output/crm_reconciliation.csv`.

| # | Source | Issue | Rows affected | Fix | Enforced by |
|---|---|---|---:|---|---|
| I1 | CRM leads | Duplicate `lead_id` | 1,382 | Keep the first record per `lead_id` | `01_staging` → `stg_leads`; DQ01 (warning) |
| I2 | CRM leads | Country not ISO-2 ("GER", "Deutschland", "de ", "Österreich", "España") | 3,878 | Mapping table to DE, AT, NL, FR, ES, IT | `01_staging`; DQ02 (warning) |
| I3 | Billing invoices | Duplicate `invoice_id` from the new billing tool (from 2025-09) | 1,992 | De-duplicate on `invoice_id` | `01_staging` → `stg_invoices`; DQ03 (**critical**) |
| I4 | Subscriptions | Annual plans created from 2025-09-01 exported with MRR = annual amount (12x) | 235 rows | MRR = annual price / 12 when the exported MRR equals 12x the grid value | `01_staging` → `stg_subscriptions.mrr_net`; DQ04 (**critical**) |
| I5 | Subscriptions vs invoices | Reported MRR drifts from invoice MRR | 14 months out of tolerance (> 2 %), from 2025-09; 27.4 % in Oct 2026 | Reconciled MRR (after I3 and I4) used everywhere; gap 0 after the fix | `07_billing_reconciliation`; DQ11 (**critical**) |
| I6 | CRM trials vs billing | `converted_flag` disagrees with billing | 612 complete trials (0.85 %): 496 won not billed, 116 billed not flagged | Billing is the source of truth for "paid" | `trial_facts.paid`; DQ06 (info) |
| I7 | Support tickets | `last_ticket_category` stored as of today, not as of the prediction date (leak) | 97 % of "cancellation" flags dated after the snapshot | Feature built as of the snapshot date only | `09_activation_drivers` (`last_cat_asof`); `src/churn_model.py` |
| I8 | Legacy KPI report | Two conversion definitions, MRR gross of VAT, logo churn labelled MRR churn | All months | Replaced by the metric layer | `03_metric_layer` (`out_legacy_audit`); `legacy_report_review.md` |
| I9 | New MRR (calendar) | Months have 18 to 23 German working days, which moves raw monthly totals | Every month | Compare per German working day (Nager.Date) with a control limit | `13_false_signal_working_days` |
| I10 | Eurostat `isoc_eb_ics` | Only 2018, 2020 and 2023; indicator `E_INV4R_AP` almost empty; related datasets `isoc_eb_eis` / `isoc_eb_eiv` return 404 | n/a | Use `E_INV4S_AP` (sending) and the paper indicator only | `src/collect_public.py` |
| I11 | Wikimedia pageviews | An interest index, not sales; very low before 2024 (13 views in Dec 2023) | n/a | Used only to shape simulated demand (capped at x4) | `src/simulate_revops.py` |
| I12 | Price history | Archived price pages (Wayback, 07/2025-08/2026) contain no prices in the HTML | n/a | No price change claimed; current grid only | `docs/assumptions.md` |
| I13 | UStG pages | Encoded `iso-8859-1` | n/a | Decoded explicitly | `src/collect_public.py` |

Status: `python src/dq_monitor.py` exits **1** on the raw export (DQ03, DQ04, DQ11 fail) and
`python src/dq_monitor.py --stage fixed` exits **0** (all critical checks pass).
