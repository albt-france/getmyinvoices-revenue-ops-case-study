# Impact and prioritisation (M9, M10)

Three candidate actions, scored on **impact**, **effort** and **confidence in the data**. Inputs:
`data/output/impact_estimates.csv` (computed by `src/key_numbers.py`), headline strings in `key_numbers.json`.
All money figures are on the simulated account base (SIMULATED, fictional scale).

## Scoring

| Action | Impact (range, central) | Effort | Confidence in the data | Priority |
|---|---|---|---|---|
| **A1** Send the guided portal-setup e-mail to every trial with 0-49 staff | +€33,745 MRR after 12 monthly trial cohorts (€13,979-€53,422) | Low: e-mail already built and tested | **High**: randomised 50/50 test, no sample-ratio mismatch, 95 % CI excludes 0 | **Do now** |
| **A2** Fix the billing export (annual MRR / 12, duplicate-id guard) and run `dq_monitor` monthly | Removes a €334,316 MRR over-statement (27.4 % in Oct 2026); a reporting error, not lost revenue | Low to medium: export mapping + automated check (built) | **High**: deterministic reconciliation to invoices, gap 0 after the fix | **Do now** (every other KPI depends on it) |
| **A3** Connector alerting: weekly portal tickets ≥ 4x the 8-week median and ≥ 20 tickets | €4,835 MRR saved per P017-like incident (€2,418-€7,253) | Medium: alert on support data + on-call routine | **Medium**: one incident, exposed vs non-exposed (observational); avoided share is an assumption | **Next** |

"MRR at stake" for the growth actions (A1 central + A3 central) = **€38,580**. A2 is kept out of that sum because it
corrects a number rather than adding revenue.

## How each impact is estimated
- **A1.** Monthly trials per segment (average Apr-Sep 2026) × A/B lift in that segment (0-9: +3.0 pts, 10-49: +5.1 pts)
  × Oct-2026 MRR per account of the segment, summed over 12 monthly cohorts with the 2026 logo churn applied (before
  expansion). Low and high scale the central value by the 0-49 confidence interval (+1.6 / +6.0 vs +3.8 pts).
  Not extended to 50+ staff (-1.4 pts, CI includes 0).
- **A2.** Reported minus reconciled MRR in Oct 2026 (`mrr_reconciliation.csv`). The value of the fix is decision quality:
  without it, MRR growth since Sep 2025 looks 27.4 % stronger than it is and the legacy report shows +47.0 %.
- **A3.** Excess 60-day churn of the 1,876 accounts exposed to the P017 outage (€9,670 MRR) × an assumed 25 / 50 / 75 %
  avoided by detecting the spike within a business day (`incident_summary.csv`). The rule flagged P017 and no other
  portal in 33 months (`portal_alerts.csv`).

## Success metrics and decision thresholds

| Action | Success metric | Decision threshold | Review |
|---|---|---|---|
| A1 | Trial-to-paid of 0-49 staff trials vs a **10 % holdout** | Keep if the holdout gap stays above **+1.5 pts** after 8 weeks; stop if the CI includes 0 at 12 weeks | Weekly readout, decision at week 8 |
| A2 | Subscription vs invoice MRR gap; duplicate invoice ids | Gap **< 0.5 %** and **0** duplicates every month (`dq_monitor` exit code 0) | Monthly, before the KPI report is sent |
| A3 | Hours from first ticket spike to alert; 60-day churn of exposed accounts | Alert within **1 business day**; exposed churn ratio **< 1.3x** (P017: 2.2x) | After each incident |

## Not prioritised (watch list)
- **Spain acquisition mix.** CAC €2,726 vs €898 in Germany and payback 37.6 vs 10.2 months (`cac_launch.csv`). Paid
  search and paid social drive 102 of 125 Spanish accounts at €2,159 and €2,523 per account; the partner channel is cheaper
  (€966) but has only 9 accounts (`cac_channel.csv`). Confidence is low (seven months, small channel counts), so this is a
  test to design, not an action to scale.
- **Churn model.** Rebuild without the leaked ticket field before any use: the honest AUC (0.71) adds little over usage,
  plan and segment alone.
