# AI output validation log (M14, M15)

Seven statements of the kind an AI assistant typically produces when asked to summarise a RevOps dataset or the
e-invoicing context. They were written for this exercise (**no language model is called in this repository**) and each
one is checked against the data (`data/output/`) or the primary source before it can be reused.

Verdicts: **Correct**, **Partly correct**, **Wrong**, **Unverifiable as stated**. Business figures are from the
simulated account base (SIMULATED, fictional scale). Legal text is quoted as a source, not as legal advice.

| # | Statement | Check | Source | Verdict | Corrected statement |
|---|---|---|---|---|---|
| C1 | "Conversion fell in Q1 2025 because lead quality got worse." | Conversion by segment and at the 2024 mix | `conversion_quarterly.csv`, `conversion_segment_quarterly.csv` | **Wrong** | Raw trial-to-paid fell 5.9 pts (17.5 % → 11.6 %) but moved +0.1 pts at constant mix: the share of micro firms rose from 54 % to 79 %, and conversion within segments was flat or up (250+: -4.5 pts on 298 trials, within noise). |
| C2 | "E-invoicing became mandatory for everyone in Germany in 2025." | Read the transition rule in the official text | UStG §27 Abs. 38, `https://www.gesetze-im-internet.de/ustg_1980/__27.html` (read 2026-11-28; `data/public/ustg_facts.csv`) | **Wrong** | §27 Abs. 38 still permits paper (or, with the recipient's consent, another electronic format) for sales made in 2025 and 2026, until **31 Dec 2026**; for sales made in 2027, until **31 Dec 2027** if the issuer's prior-year total turnover was at most **€800,000** (and, separately, for EDI invoices). §14 defines the "elektronische Rechnung" as a structured format. Not legal advice. |
| C3 | "MRR has grown strongly since September 2025." | Reconcile subscription MRR with invoices | `mrr_reconciliation.csv`, `e3_summary.csv` | **Wrong** | Part of the growth is a billing-export artefact: new annual plans are booked at the annual amount and 1,992 invoice ids are duplicated. Reported MRR is 27.4 % above invoices in Oct 2026 (€1,556,319 vs €1,222,003). |
| C4 | "The churn model is excellent: AUC 0.96, ticket category is the best predictor." | Compare feature timestamps with the prediction date; retrain without the late value | `model_auc.csv`, `leakage_check.csv` | **Wrong** | The "cancellation" ticket is logged after the customer has left (97 % of flags dated after the snapshot). Dated correctly, AUC is 0.71, the same as usage, plan and segment alone. |
| C5 | "Trials that connect 3 portals in week one convert 21.5 pts more, so activation adds 21.5 pts of conversion." | Adjust for company size; compare with the randomised test | `activation_gap.csv`, `activation_logit.csv`, `experiment_readout.csv` | **Partly correct** | The 21.5-pt gap is real but partly a size effect: 14.4 pts at equal segment, and the A/B implies about 13.3 pts per extra activation in 0-49 staff firms. |
| C6 | "New MRR fell 4 % in February 2026: demand is weakening." | Normalise by German working days (Nager.Date) and compare with a control limit | `false_signal.csv` | **Wrong** | Feb 2026 had 20 working days vs 21 in January: per working day new MRR is +0.3 %. A raw rule (month-on-month ≤ -3 %) fired 16 times in 33 months; the working-day control chart escalated once (Feb 2025). |
| C7 | "GetMyInvoices connects to over 10,000 portals." | Count published portal pages in the public sitemap | `data/public/portal_sitemap_count.csv` (29 English portal sitemaps, read 2026-11-28) | **Unverifiable as stated** | "Over 10,000 portals" is a company claim (getmyinvoices.com, read 2026-11-28). The public sitemap lists 10,212 English portal pages, which is consistent with the claim but counts pages, not active connectors. |

## Rules applied
1. A number is reused only if it can be traced to a file in `data/output/`, `data/public/` or a dated primary source.
2. Causal wording ("because", "drives") needs a randomised test or a standardisation that rules out mix; otherwise the
   statement is downgraded to correlation (see `hypothesis_log.md`).
3. Legal statements quote the official text and its date; no interpretation beyond the text.
4. Company figures are labelled "company claim" with the page and the date read.
