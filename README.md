# GetMyInvoices: trial-to-paid did not fall at constant mix (+0.1 pts), reported MRR is 27.4% too high, and three fixes come first

**[Read the report (PDF)](https://albt-france.github.io/getmyinvoices-revenue-ops-case-study/report/GetMyInvoices_RevOps_Case_Study.pdf) · [Open the interactive dashboard](https://albt-france.github.io/getmyinvoices-revenue-ops-case-study/dashboard/)**

<sub>Repository copies: [site/report/GetMyInvoices_RevOps_Case_Study.pdf](site/report/GetMyInvoices_RevOps_Case_Study.pdf) · [site/dashboard/index.html](site/dashboard/index.html)</sub>

A Revenue Operations Analyst (Freelance / Contract) case study: **in an invoice-collection SaaS riding the German e-invoicing deadline, what really moves trials, conversion, retention and MRR, which reported numbers are wrong, and which three actions come first, with what success metric?**
It uses real public data (Eurostat, Wikimedia pageviews, Nager.Date public holidays, the German VAT law, the GetMyInvoices price list and portal sitemap) and a **simulated** account base at a fictional scale (marketing, CRM, product, billing and support exports plus an old KPI report), labelled PUBLIC DATA, SIMULATED or PUBLIC + SIMULATED on every visual.
The simulated customers, revenue, funnels and tickets are fictional and are not GetMyInvoices's data.

## Four key results
1. **The Q1 2025 conversion drop is a mix effect (simulated).** Raw trial-to-paid fell -5.9 pts year on year (17.5% → 11.6%), but at the 2024 segment mix it moved +0.1 pts: the e-invoicing wave (German trials per working day up to x3.8 the baseline) brought micro firms, 54% → 79% of trials. The 0-9, 10-49 and 50-249 segments were flat or up; 250+ was -4.5 pts on 298 trials, within noise.
2. **Reported MRR is overstated by 27.4% in Oct 2026 (simulated).** Since the new billing tool (Sep 2025), new annual plans are exported at the annual amount: €1,556,319 reported vs €1,222,003 reconciled to invoices, €334,316 a month too high, plus 1,992 duplicated invoice ids. The old KPI report, gross of VAT, was 47.0% too high.
3. **Early portal setup is causal, but smaller than it looks (simulated).** Activated trials convert 21.5 pts more; at equal company size the gap is 14.4 pts, and the randomised guided-setup e-mail gives +3.8 pts [+1.6, +6.0] pts for 0-49 staff (-1.4 pts for 50+), i.e. 13.3 pts per extra activated trial.
4. **A false alarm avoided (simulated).** New MRR fell -4.0% from January to February 2026, but per German working day it rose +0.3%: the raw -3% rule fired 16 times in 33 months, the working-day control chart escalated 1 (Feb 2025, end of the demand wave).

![Report overview (page 0)](docs/img/report_overview.png)

## What to fix first
| Action | Impact | Effort · data confidence | Keep if |
|---|---|---|---|
| A1 guided portal-setup e-mail for every 0-49 staff trial | €33,745 MRR after 12 monthly cohorts (€13,979-€53,422) | low · high (randomised) | holdout gap above +1.5 pts after 8 weeks |
| A2 fix the billing export (annual price / 12, duplicate guard) and run `dq_monitor` monthly | €334,316 MRR misreported (a reporting error, not revenue) | low to medium · high (reconciled) | gap below 0.5%, 0 duplicates, exit code 0 |
| A3 connector alerting (tickets ≥ 4x the 8-week median) | €4,835 MRR saved per incident like P017 | medium · medium (one incident) | alert within 1 business day |

MRR at stake (A1 + A3, central): **€38,580**. Spain is a watch list, not an action: CAC €2,726, x3.0 Germany (€898), payback 37.6 months vs 10.2 months.

## Mission → deliverable
| Mission in the posting | Where |
|---|---|
| M1 customer journey (acquisition, conversion, retention, revenue) | `sql/04`, `06`, `08`; PDF p. 2-3; dashboard tabs 1-3 |
| M2 consistent metrics across teams | `sql/03_metric_layer.sql`, `docs/metric_dictionary.md` (15 metrics) |
| M3 extract, combine, clean, validate | `sql/01_staging.sql`, `02_dq_checks.sql`, `07_billing_reconciliation.sql` |
| M4 study changes (funnel, conversion, retention, cost, revenue) | PDF p. 2-3, 5; dashboard tabs 1-2 |
| M5 find causes, not only describe | mix adjustment (`sql/05`), size control (`sql/09`), incident study (`sql/10`) |
| M6 review existing reports | `docs/legacy_report_review.md` (3 defects quantified) |
| M7 hypotheses validated by data · M8 evidence vs correlation vs opinion | `docs/hypothesis_log.md` |
| M9 impact and success metrics · M10 priorities by impact, effort, data confidence | `docs/impact_and_prioritisation.md`, PDF p. 5 |
| M11 present for decisions | PDF, `docs/decision_memo.md` |
| M12 dashboards, data models, automation | dashboard (5 tabs), `src/dq_monitor.py` |
| M13 evaluate implemented changes | `sql/11_experiment_readout.sql`, `docs/experiment_readout.md` |
| M14 use AI tools · M15 validate AI outputs | `docs/ai_validation_log.md` (7 claims checked against data and the law) |
| M16 document definitions, logic, assumptions, limits | `docs/metric_dictionary.md`, `docs/assumptions.md`, `docs/data_issues_log.md` |

## Key figures
Every figure below is computed once (`data/output/key_numbers.json`) and copied identically into the PDF and the dashboard.

| Figure | Value |
|---|---|
| German enterprises (10+ staff) sending automatable e-invoices, 2018 → 2023 (Eurostat, PUBLIC) | 16.52% → 24.41% |
| German enterprises (10+ staff) sending paper invoices, 2023 · Italy e-invoices, 2023 (PUBLIC) | 90.12% · 97.46% |
| Enterprises in Germany, 2024 (Eurostat, PUBLIC) | 3,236,281 |
| Peak monthly de.wikipedia views of “E-Rechnung” (Jan 2025, PUBLIC) | 547 |
| English portal pages in the public GetMyInvoices sitemap (PUBLIC; the company claims “over 10,000 portals”) | 10,212 |
| Peak German trials per working day vs the H1-2024 baseline | x3.8 |
| Trial-to-paid Q1 2024 → Q1 2025, raw | 17.5% → 11.6% (-5.9 pts) |
| Same, at the 2024 segment mix | +0.1 pts |
| Share of trials from 0-9 staff firms, Q1 2024 → Q1 2025 | 54% → 79% |
| Reported MRR above reconciled MRR, Oct 2026 | 27.4% (€334,316) |
| Reported vs reconciled MRR, Oct 2026 | €1,556,319 vs €1,222,003 |
| Duplicated invoice ids from the new billing tool | 1,992 |
| Old KPI report MRR above reconciled MRR, Oct 2026 | 47.0% |
| Monthly logo churn vs revenue churn (average) | 1.59% vs 1.25% |
| 12-month NRR · GRR, Oct 2026 | 90.0% · 83.6% |
| Activation gap: raw · at equal company size · A/B per activation | 21.5 pts · 14.4 pts · 13.3 pts |
| Guided-setup e-mail, 0-49 staff (95% CI) · 50+ staff | +3.8 pts ([+1.6, +6.0] pts) · -1.4 pts |
| Churn model AUC with the leaked field · without | 0.96 · 0.71 |
| Portal P017 outage: invoices · tickets · 60-day churn · excess churn | -80% · x4.3 · x2.2 · €9,670 MRR |
| CAC Germany · Spain · ratio | €898 · €2,726 · x3.0 |
| CAC payback Spain · Germany | 37.6 months · 10.2 months |
| New MRR Feb vs Jan 2026: raw · per working day | -4.0% · +0.3% |
| Raw-rule alerts · control-chart escalations (33 months) | 16 · 1 |
| A1 impact (central, range) · A3 impact per incident · MRR at stake | €33,745 (€13,979-€53,422) · €4,835 · €38,580 |

## What is in the repository
| Path | Content |
|---|---|
| `sql/` | DuckDB: `01_staging` to `13_false_signal_working_days`, plus `99_tests.sql` (36 tests, one per simulated event E1-E8 and F1 for the false signal). |
| `src/` | Collection (polite, cached), simulation (`simulate_revops.py`, seed 42), SQL runner, churn model, comparison with the hidden truth, key numbers, `dq_monitor.py`, dashboard, PDF. |
| `notebooks/` | One executed notebook (`getmyinvoices_revops.ipynb`) reading `data/output/`. |
| `docs/` | Metric dictionary, legacy report review, hypothesis log, impact and prioritisation, experiment readout, AI validation log, decision memo, data issues log, assumptions. |
| `data/public/`, `data/output/` | Derived public tables; SQL results (`truth_comparison.csv` shows planted vs found events). The simulated exports are re-created by the simulation (not stored). |
| `outputs/` | `dq_status.json` and `dq_summary.md` written by the data-quality monitor. |

## Methods
- **Reconcile and define**: DuckDB staging of five simulated exports (country codes such as “GER” / “Deutschland”, duplicates), 11 data-quality checks, one metric layer (trial, activation, paid, MRR net of VAT, revenue and logo churn, NRR / GRR, CAC, payback).
- **Explain, not describe**: conversion standardised on the 2024 segment mix (Simpson check, total and segments in one chart), activation gap within size segments, a randomised A/B with confidence intervals and a sample-ratio check, exposed vs unexposed accounts for the P017 outage, a leakage check on the churn model (feature date ≤ prediction date), a working-day control chart for new MRR.
- **Automation**: `src/dq_monitor.py` re-runs the quality and reconciliation checks, writes `outputs/dq_status.json` and exits with code 1 when a critical check fails (it does on the raw billing export) and 0 after the fix. It replaces a manual monthly check.
- **Proof**: 8 planted events and 1 false signal; every one is found by a rule and a SQL test, and `src/compare_truth.py` compares the findings with the hidden truth by script (9 of 9 match).
- **AI outputs checked**: 7 assistant-style statements tested against the data and the official law text (5 wrong, 1 partly correct, 1 unverifiable as stated).

## How to re-run
From the repository root (Windows, Python 3.10+, Microsoft Edge for the PDF):

```
pip install -r requirements.txt
python run_all.py
```

`run_all.py` runs, in order and stopping at the first error: public data (from `data/public/`; `--collect` re-downloads the sources politely) → simulation → SQL and tests → churn model → comparison with the hidden truth → key numbers → `dq_monitor.py` (raw: exit 1 expected; fixed: exit 0) → dashboard → PDF → notebook.

## Sources and licences
| Source | Use | Terms |
|---|---|---|
| Eurostat `isoc_eb_ics` (e-invoicing) and `sbs_sc_ovw` (enterprises), API | market context, segment weights | Eurostat reuse policy (CC BY 4.0) |
| Wikimedia REST API, de.wikipedia pageviews of “E-Rechnung” | demand index calibrating simulated trials | CC0 |
| Nager.Date public holidays 2024-2026 (DE, AT, ES, IT, FR, NL) | working days (false-signal test) | free public API (open source, MIT) |
| gesetze-im-internet.de, UStG §14 and §27 Abs. 38 | legal deadlines, quoted as written | official German federal law |
| getmyinvoices.com (home page, prices, portal sitemap) and the company's job board | company claims, price grid, open roles | read only, cited with date (28 Nov 2026) |

## Limits
- Customers, revenue, funnels, tickets and the A/B test are **simulated at a fictional scale**: they show the method, not GetMyInvoices' results. Company figures are quoted as company claims.
- Pageviews measure interest, not purchases; Eurostat covers firms with 10+ staff and only three survey years (2018, 2020, 2023).
- Gross margin (80%), the share of churn avoided by alerting (25-75%) and segment propensities are assumptions (`docs/assumptions.md`).
- The German VAT transition rule is quoted from the law text, not interpreted: nothing here is tax or legal advice.

## AI note
AI-assisted workflow: I used Claude, mainly to write scripts faster. I drove the project: I defined the questions, chose and validated the data sources, made the analytical decisions and checked every result.

---
Independent case study based on public data · not affiliated with or endorsed by GetMyInvoices
