# Assumptions

The business data in this case study is **simulated** (`src/simulate_revops.py`, seed 42): a fictional SaaS account
base priced on the public GetMyInvoices grid. It is **not** GetMyInvoices data, and its scale is fictional. This file
lists every assumption behind the simulation and the calculations, and which public source calibrates it.

## Scope
- Period: 2024-01-01 to 2026-10-31 (billing export from 2023-01-01 so that annual plans cover 2024 MRR).
- Accounts `A000001…`; countries DE (76 % of trials), AT, NL, FR, ES (from 2026-04-01), IT (from 2026-10-01).
- 73,739 trials, 11,046 paid from trials plus 4,000 accounts already paying on 2024-01-01; 304,078 invoice rows;
  1,334,837 weekly product rows; 48,735 support tickets.

## Calibrated on public data
| Input | Source (read 2026-11-28) | Use |
|---|---|---|
| Company-size weights 0-9 / 10-49 / 50-249 / 250+ | Eurostat `sbs_sc_ovw`, 2024 enterprise counts (DE 3,236,281, of which 2,740,978 with 0-9 persons) | Segment mix of trials, combined with an assumed trial propensity per segment (1 / 4.85 / 14 / 28.7), giving a German base mix of about 45 / 33 / 15 / 7 % |
| Demand index | Wikimedia pageviews of *E-Rechnung* (de.wikipedia), monthly, peak 547 in Jan 2025 | German trials per month scale with the index, capped at x4 (E1) |
| Working days | Nager.Date public holidays, 2024-2026, 6 countries | Daily trial and sale timing; per-working-day metrics (F1) |
| Price grid | getmyinvoices.com/en/prices/: €19, €39, €59, €99, €179, €499 per month excl. VAT; -5 % annual | Plans and MRR (annual MRR = 0.95 × list price) |
| Paper vs e-invoice context | Eurostat `isoc_eb_ics` (DE e-invoices 24.41 % in 2023, paper 90.12 %) | Page 1 context only |

No price change is assumed: archived price pages (Wayback, 07/2025-08/2026) contain no prices in their HTML.

## Assumptions without a public source
| Area | Assumption |
|---|---|
| Plans | Plan mix by segment (micro firms mostly Essential / Small, 250+ mostly Advanced / Business); annual billing chosen by 2 % (0-9) to 8 % (250+) of accounts |
| Activation | ≥ 3 portals connected in the first 7 days; base activation probability 20 % (0-9) to 65 % (250+) |
| Conversion window | Paid = first subscription between trial start and trial end + 10 days (14-day trial) |
| Churn | Monthly churn hazard 3.0 % (0-9) to 1.0 % (250+), lower for activated and more engaged accounts |
| VAT | 19 % on German accounts; 0 % (reverse charge) for other EU business customers |
| Marketing | Five channels (paid search, paid social, tax-advisor partners, organic, referral) with assumed lead rates, cost per click and partner commissions; a market cost level per country calibrated so that German CAC is about €900 and Spanish CAC about 3x |
| Gross margin | 80 %, used only for CAC payback |
| Portals | 80 fictional portal ids (`P001…P080`); usage, tickets and churn depend on segment |

## Planted events (hidden truth, local file `data/_hidden_truth.csv`)
E1 German demand wave Sep 2024 - Jan 2025 (micro, organic) · E2 mix shift in Q1 2025 with stable within-segment conversion ·
E3 billing export from 2025-09-01 (annual MRR x12 on new rows, 1.5 % duplicated invoice ids) · E4 cancellation ticket
logged after churn · E5 activation partly explained by size · E6 50/50 guided-setup test 2026-03-02 to 2026-05-31
(effect in 0-49 only) · E7 Portal P017 outage 2026-02-10 to 2026-03-05 · E8 Spain launch with higher acquisition cost ·
F1 Feb-2026 new MRR equal to January per working day (raw dip -4.0 %).
`src/compare_truth.py` checks that the analysis finds all eight events and does not escalate F1 (`truth_comparison.csv`).

## Calculation assumptions
- **Mix-adjusted conversion**: direct standardisation on the 2024 segment mix.
- **E3 tolerance**: subscription vs invoice MRR gap > 2 % or any duplicated invoice id.
- **F1 rule**: escalate only when new MRR per working day falls below the trailing 6-month mean minus 2 SD.
- **E7 alert**: weekly portal tickets ≥ 4x the trailing 8-week median and ≥ 20 tickets.
- **Impact A1**: segment lift from the A/B × recent monthly trials × MRR per account, 12 cohorts, 2026 logo churn.
- **Impact A3**: alerting avoids 25 / 50 / 75 % of the excess churn of a P017-like outage (no alerting history).
