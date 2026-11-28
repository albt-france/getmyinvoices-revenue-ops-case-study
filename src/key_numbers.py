"""Compute the key numbers ONCE (data/output/key_numbers.json) and the impact estimates behind the
prioritisation (data/output/impact_estimates.csv). The PDF, dashboard and README read or copy these strings.
Run after src/run_sql.py and src/churn_model.py:  python src/key_numbers.py
"""
from __future__ import annotations

import sys

import pandas as pd

from common import OUT, PUBLIC, save_key_numbers

sys.stdout.reconfigure(encoding="utf-8")


def r(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{name}.csv")


def eur(x: float) -> str:
    return f"€{x:,.0f}"


def pts(x: float, signed: bool = True) -> str:
    return f"{x:+.1f} pts" if signed else f"{x:.1f} pts"


# ------------------------------------------------------------------ inputs
q = r("conversion_quarterly").set_index("quarter")
seg_q = r("conversion_segment_quarterly")
dem = r("demand_vs_trials")
e3 = r("e3_summary").iloc[0]
rec = r("mrr_reconciliation").set_index("month")
leg = r("legacy_audit").set_index("month")
gap = r("activation_gap").iloc[0]
ab = r("experiment_readout").set_index("slice")
auc = r("model_auc")
inc = r("incident_summary").iloc[0]
e8 = r("e8_summary").iloc[0]
fs = r("false_signal").set_index("month")
kpi = r("kpi_monthly").set_index("month")
nrr = r("nrr_grr").set_index("month")
mbc = r("mrr_by_country")
tsm = r("trials_segment_monthly")
ein = pd.read_csv(PUBLIC / "eurostat_einvoicing.csv")
ent = pd.read_csv(PUBLIC / "eurostat_enterprises.csv")
pv = pd.read_csv(PUBLIC / "pageviews_erechnung.csv")
portals = pd.read_csv(PUBLIC / "portal_sitemap_count.csv").iloc[0]

# ------------------------------------------------------------------ impact estimates (M9, M10)
churn = kpi.loc["2026-01":"2026-10", "logo_churn_rate"].mean()
survival_12 = sum((1 - churn) ** k for k in range(12))          # 12 monthly cohorts, before expansion
arpa = mbc[mbc.month == "2026-10"].groupby("segment")[["mrr", "accounts"]].sum()
arpa = arpa.mrr / arpa.accounts
trials = tsm[(tsm.month >= "2026-04") & (tsm.month <= "2026-09")].groupby("segment").trials.sum() / 6
a1_month = sum(trials[s] * ab.loc[s, "diff_pts"] / 100 * arpa[s] for s in ("0-9", "10-49"))
a1_central = a1_month * survival_12
a1_low = a1_central * ab.loc["0-49", "ci_low_pts"] / ab.loc["0-49", "diff_pts"]
a1_high = a1_central * ab.loc["0-49", "ci_high_pts"] / ab.loc["0-49", "diff_pts"]
a3_central = inc.excess_churn_mrr
impact = pd.DataFrame([
    {"action": "A1 guided portal setup e-mail for every 0-49 staff trial",
     "impact_metric": "MRR added after 12 monthly trial cohorts (net of logo churn)",
     "low": round(a1_low), "central": round(a1_central), "high": round(a1_high), "unit": "EUR MRR",
     "effort": "low (e-mail already built and tested)",
     "data_confidence": "high: randomised 50/50 test, no sample-ratio mismatch, 95% CI excludes 0",
     "success_metric": "trial-to-paid of 0-49 staff trials vs a 10% holdout",
     "decision_threshold": "keep if the holdout gap stays above +1.5 pts after 8 weeks"},
    {"action": "A2 fix the billing export (annual MRR / 12, duplicate guard) and run dq_monitor monthly",
     "impact_metric": "MRR over-reported in Oct 2026 (reporting error, not revenue)",
     "low": round(e3.overstatement_eur_oct_2026), "central": round(e3.overstatement_eur_oct_2026),
     "high": round(e3.overstatement_eur_oct_2026), "unit": "EUR MRR misreported",
     "effort": "low to medium (export mapping + automated check)",
     "data_confidence": "high: deterministic reconciliation to invoices, gap 0 after the fix",
     "success_metric": "subscription vs invoice MRR gap and duplicate invoice ids",
     "decision_threshold": "gap < 0.5% and 0 duplicates every month (dq_monitor exit code 0)"},
    {"action": "A3 connector alerting: portal ticket spike >= 4x the 8-week median",
     "impact_metric": "excess churn MRR from one outage like P017 (alerting assumed to avoid 25-75% of it)",
     "low": round(a3_central * .25), "central": round(a3_central * .5), "high": round(a3_central * .75),
     "unit": "EUR MRR saved per incident",
     "effort": "medium (alert on support data + on-call routine)",
     "data_confidence": "medium: one incident, exposed vs non-exposed comparison (observational)",
     "success_metric": "hours from first spike to alert; 60-day churn of exposed accounts",
     "decision_threshold": "alert within 1 business day; exposed churn ratio < 1.3x"},
])
impact.to_csv(OUT / "impact_estimates.csv", index=False)
mrr_at_stake = a1_central + a3_central * .5

# ------------------------------------------------------------------ key numbers (display strings)
q1, q1ly = q.loc["2025Q1"], q.loc["2024Q1"]
nums = {
    # public
    "de_einvoice_2023": "24.41%",
    "de_einvoice_2018": f"{ein[(ein.geo == 'DE') & (ein.year == 2018) & (ein.indic_is == 'E_INV4S_AP') & (ein.size_emp == 'GE10')].value.iloc[0]:.2f}%",
    "de_paper_2023": f"{ein[(ein.geo == 'DE') & (ein.year == 2023) & (ein.indic_is == 'E_INV4S_PMP') & (ein.size_emp == 'GE10')].value.iloc[0]:.2f}%",
    "it_einvoice_2023": f"{ein[(ein.geo == 'IT') & (ein.year == 2023) & (ein.indic_is == 'E_INV4S_AP') & (ein.size_emp == 'GE10')].value.iloc[0]:.2f}%",
    "de_enterprises_2024": f"{int(ent[(ent.geo == 'DE') & (ent.year == 2024) & (ent.size_emp == 'TOTAL')].value.iloc[0]):,}",
    "pageviews_peak": f"{int(pv.views.max())}",
    "portal_pages": f"{int(portals.en_portal_pages):,}",
    # E1 / E2
    "wave_peak_ratio": f"x{dem.ratio_to_baseline.max():.1f}",
    "conv_raw_yoy_q1_2025": pts(q1.yoy_raw_pts),
    "conv_adj_yoy_q1_2025": pts(q1.yoy_adj_pts),
    "conv_raw_q1_2025": f"{q1.raw_conv:.1%}",
    "conv_raw_q1_2024": f"{q1ly.raw_conv:.1%}",
    "micro_share_q1_2025": f"{q1.micro_share:.0%}",
    "micro_share_q1_2024": f"{q1ly.micro_share:.0%}",
    # E3 / legacy
    "mrr_overstatement_oct_2026": f"{e3.overstatement_oct_2026:.1%}",
    "mrr_overstatement_eur": eur(e3.overstatement_eur_oct_2026),
    "mrr_reported_oct_2026": eur(rec.loc["2026-10", "mrr_reported"]),
    "mrr_reconciled_oct_2026": eur(rec.loc["2026-10", "mrr_subs_fixed"]),
    "dup_invoices": f"{int(e3.dup_invoices):,}",
    "legacy_mrr_overstatement_oct_2026": f"{leg.loc['2026-10', 'legacy_mrr_overstatement']:.1%}",
    "logo_churn_avg": f"{leg.loc['2024-02':, 'logo_churn_rate'].mean():.2%}",
    "revenue_churn_avg": f"{leg.loc['2024-02':, 'revenue_churn_rate'].mean():.2%}",
    "nrr_oct_2026": f"{nrr.loc['2026-10', 'nrr']:.1%}",
    "grr_oct_2026": f"{nrr.loc['2026-10', 'grr']:.1%}",
    # E5 / E6 / E4
    "activation_raw_gap": pts(gap.raw_gap_pts, False),
    "activation_adj_gap": pts(gap.segment_adjusted_gap_pts, False),
    "ab_effect_0_49": pts(ab.loc["0-49", "diff_pts"]),
    "ab_ci_0_49": f"[{ab.loc['0-49', 'ci_low_pts']:+.1f}, {ab.loc['0-49', 'ci_high_pts']:+.1f}] pts",
    "ab_effect_50_plus": pts(ab.loc["50+", "diff_pts"]),
    "ab_wald_per_activation": pts(ab.loc["0-49", "wald_pts_per_activation"], False),
    "auc_with_leak": f"{auc.auc_test.iloc[0]:.2f}",
    "auc_without_leak": f"{auc.auc_test.iloc[1]:.2f}",
    # E7 / E8 / F1
    "p017_invoice_drop": f"{inc.exposed_inv_change:.0%}",
    "p017_ticket_ratio": f"x{inc.ticket_ratio_vs_others:.1f}",
    "p017_churn_ratio": f"x{inc.churn_ratio:.1f}",
    "p017_excess_churn_mrr": eur(inc.excess_churn_mrr),
    "cac_de": eur(e8.cac_de),
    "cac_es": eur(e8.cac_es),
    "cac_ratio_es_de": f"x{e8.cac_ratio_es_de:.1f}",
    "payback_es": f"{e8.payback_es:.1f} months",
    "payback_de": f"{e8.payback_de:.1f} months",
    "f1_raw_mom": f"{fs.loc['2026-02', 'mom_raw']:+.1%}",
    "f1_per_wd_mom": f"{fs.loc['2026-02', 'mom_per_wd']:+.1%}",
    "f1_raw_alerts": f"{int(fs.raw_alert.sum())}",
    "f1_escalations": f"{int(fs.escalate.sum())}",
    # impact
    "a1_mrr_central": eur(a1_central),
    "a1_mrr_range": f"{eur(a1_low)}-{eur(a1_high)}",
    "a3_mrr_central": eur(a3_central * .5),
    "mrr_at_stake": eur(mrr_at_stake),
}
save_key_numbers(nums)
print(len(nums), "key numbers; MRR at stake", nums["mrr_at_stake"], "; A1", nums["a1_mrr_range"])
