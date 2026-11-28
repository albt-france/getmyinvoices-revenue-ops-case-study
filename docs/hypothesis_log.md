# Hypothesis log (M5, M7, M8)

Each hypothesis is written **before** looking at the result, tested with a named query, and classified:

- **Evidence**: supported by a test that rules out the obvious alternatives (randomised test, reconciliation, standardisation).
- **Correlation only**: the pattern is real but observational; other causes are not ruled out.
- **Assumption**: used in a calculation but not tested with the data available.
- **Rejected**: the data contradicts it.

All figures are from the simulated account base (SIMULATED, fictional scale); file = `data/output/<name>.csv` unless stated.

| # | Hypothesis | Test (query) | Result | Status |
|---|---|---|---|---|
| H1 | The Q1-2025 drop in trial-to-paid comes from the trial **mix** (more micro firms), not from worse conversion | `05_mix_adjusted_conversion`: conversion standardised on the 2024 segment mix | Raw -5.9 pts YoY (17.5 % → 11.6 %), +0.1 pts at constant mix; micro share of trials 54 % → 79 % (`conversion_quarterly`) | **Evidence** |
| H2 | Conversion fell because **lead quality** got worse | Same query, segment by segment | 0-9: -0.01 pts, 10-49: +0.15, 50-249: +2.45; 250+: -4.45 pts on 298 trials, within one standard error (4.26 pts) (`conversion_segment_quarterly`) | **Rejected** |
| H3 | The German trial wave (Sep 2024 - Jan 2025) follows public interest in e-invoicing | `04_funnel`: trials per working day vs *E-Rechnung* pageviews, by segment and channel | Trials ≥ 3x baseline exactly 2024-09..2025-01, peak x3.8; 0-9 organic trials vs pageviews corr 0.96 (`demand_vs_trials`, `trials_pageviews_corr`) | **Correlation only** (pageviews are an interest index, not a cause) |
| H4 | MRR growth since Sep 2025 is real growth | `07_billing_reconciliation`: subscription MRR vs invoice MRR, duplicate invoice ids | Reported MRR 27.4 % above invoices in Oct 2026 (€334,316); gap 0 after the fix; 1,992 duplicated ids (`e3_summary`) | **Rejected** (billing export artefact) |
| H5 | The 21.5-pt conversion gap between activated and non-activated trials is all causal | `09_activation_drivers`: raw gap vs gap at equal segment (logistic model with segment) | 30.1 % vs 8.7 % = 21.5 pts raw; 14.4 pts at equal segment (`activation_gap`, `activation_logit`) | **Rejected** as stated; the 14.4 pts are **Correlation only** |
| H6 | Helping micro and small firms connect portals early raises conversion | `11_experiment_readout`: randomised 50/50 guided-setup e-mail, 2026-03-02..2026-05-31 | 0-49 staff: +3.8 pts [+1.6, +6.0], activation +28.4 pts, SRM chi² 0.12 (`experiment_readout`, `experiment_srm`); about 13.3 pts of conversion per extra activation | **Evidence** |
| H7 | The same e-mail also works for 50+ staff | Same query, 50+ slice | -1.4 pts, 95 % CI [-7.8, +5.0], activation unchanged | **Rejected** (no detectable effect) |
| H8 | The last support ticket category predicts churn (AUC 0.96) | `09_activation_drivers` + `src/churn_model.py`: feature timestamp ≤ prediction date | 97 % of the "cancellation" flags are dated after the snapshot; AUC 0.71 without the leaked value, 0.71 for usage, plan and segment alone (`model_auc`, `leakage_check`) | **Rejected** (information leakage) |
| H9 | The Portal P017 outage increased churn among its users | `10_portal_incident`: exposed vs non-exposed accounts | Invoices -80 %, tickets x4.3, 60-day churn x2.2 (6.9 % vs 3.1 %), excess churn €9,670 MRR (`incident_summary`) | **Correlation only** (one incident, observational, but timing and dose are consistent) |
| H10 | Spain costs about three times more to acquire than Germany | `12_cac_payback`: CAC and payback by country, launch window Apr-Oct 2026 | CAC €2,726 vs €898 (x3.0); payback 37.6 vs 10.2 months; 125 Spanish accounts (`cac_launch`) | **Evidence** for the measured window; future CAC is an **Assumption** |
| H11 | The -4.0 % new MRR in Feb 2026 vs Jan is a demand drop worth escalating | `13_false_signal_working_days`: new MRR per German working day (Nager.Date) + 6-month control limit | Per working day +0.3 % (20 vs 21 working days); the raw rule fired 16 times in 33 months, the control chart once (`false_signal`) | **Rejected** (calendar effect) |
| H12 | The Feb 2025 drop (-37.9 % raw, -32.0 % per working day) is real | Same query | Below the control limit: the only escalation; it coincides with the end of the trial wave | **Evidence** of a real drop; its cause is **Correlation only** |
| H13 | The legacy "MRR churn" measures revenue churn | `03_metric_layer`: legacy audit | It is logo churn: 1.59 % vs 1.25 % revenue churn (`legacy_defects`) | **Rejected** |
| H14 | Gross margin is 80 % (used for payback) | none (no cost data) | Payback figures scale with it | **Assumption** |
| H15 | Connector alerting would avoid 25-75 % of the excess churn of an outage | none (no alerting history) | Range used in `impact_and_prioritisation.md` (€2,418-€7,253 per incident) | **Assumption** |

## What is not claimed
- No claim that pageviews or the legal change *caused* GetMyInvoices' real trials: the real company's data is not public.
- No claim about the real P017-like connectors: the portal ids are fictional.
