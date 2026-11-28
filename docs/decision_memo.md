# Decision memo: what moved trial-to-paid, and what to fix first

**To:** Revenue leadership · **From:** Revenue Operations · **Data:** simulated account base on the public GetMyInvoices
price grid (SIMULATED, fictional scale), Jan 2024 - Oct 2026; public context from Eurostat, Wikimedia and UStG.

## Context
German firms still mostly invoice on paper (90.12 % sent paper invoices in 2023, Eurostat) and the UStG §27 Abs. 38
transition lets paper continue for 2025-2026 sales until 31 Dec 2026. Interest in e-invoicing peaked in Jan 2025
(547 monthly *E-Rechnung* pageviews). In the simulated base, German trials rose to x3.8 the H1-2024 baseline during
Sep 2024 - Jan 2025, mostly micro firms arriving through organic search.

## What we found
1. **Conversion did not fall; the trial mix did.** Trial-to-paid dropped from 17.5 % to 11.6 % (-5.9 pts) in Q1 2025,
   but at the 2024 segment mix it moved +0.1 pts. Micro firms went from 54 % to 79 % of trials.
2. **Reported MRR is overstated by 27.4 %** (Oct 2026: €1,556,319 reported vs €1,222,003 reconciled to invoices). The new
   billing export books annual plans at the annual amount since Sep 2025 and duplicated 1,992 invoice ids. The legacy KPI
   report adds VAT on top: +47.0 %.
3. **Early portal setup matters, but less than dashboards suggest.** Activated trials convert 21.5 pts more; 14.4 pts at
   equal company size. The randomised guided-setup e-mail added **+3.8 pts [+1.6, +6.0]** for 0-49 staff, nothing for 50+.
4. **Two alarms that should not be raised:** the churn model's AUC 0.96 is a leak (0.71 when dated correctly), and the
   -4.0 % new MRR in Feb 2026 is +0.3 % per working day.

## Decisions requested

| # | Decision | Impact | Effort | Confidence | Success metric and threshold |
|---|---|---|---|---|---|
| 1 | Roll out the guided-setup e-mail to all 0-49 staff trials (not 50+), with a 10 % holdout | +€33,745 MRR after 12 cohorts (€13,979-€53,422) | Low | High (randomised test) | Holdout gap > +1.5 pts at week 8 |
| 2 | Fix the billing export (annual MRR / 12, duplicate guard) and gate the monthly KPI report on `dq_monitor` | Corrects a €334,316 MRR over-statement | Low-medium | High (reconciliation) | Gap < 0.5 %, 0 duplicates, exit code 0 |
| 3 | Alert on portal ticket spikes (≥ 4x the 8-week median) with an on-call routine | €4,835 MRR saved per P017-like incident (€2,418-€7,253) | Medium | Medium (one incident) | Alert within 1 business day; exposed churn < 1.3x |

MRR at stake for decisions 1 and 3: **€38,580**.

## Risks and limits
- All business figures are simulated; the method, not the values, is what transfers to real data.
- Decision 1 assumes the test effect holds at full roll-out; the holdout protects against that.
- Decision 3 rests on one observed outage; the avoided-churn share (25-75 %) is an assumption.
- Spain: CAC €2,726 (x3.0 Germany), payback 37.6 months after seven months; worth a channel test, not a decision yet.
- Not legal advice: UStG is quoted from the official text (read 2026-11-28).
