"""Compare what the analysis FOUND (data/output/) with the hidden truth of the simulation (data/_hidden_truth.csv,
never pushed). Exit 1 if an event is missed or the false signal is escalated.
Also writes a fingerprint of the simulated exports (row counts + SHA-1) to check that a re-run is identical.
Run after src/run_sql.py and src/churn_model.py:  python src/compare_truth.py
"""
from __future__ import annotations

import hashlib
import json
import sys

import pandas as pd

from common import DATA, OUT, RAW

sys.stdout.reconfigure(encoding="utf-8")


def r(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{name}.csv")


def found() -> dict[str, tuple[bool, str]]:
    res = {}
    d = r("demand_vs_trials")
    months = d[d.wave_flag].month.tolist()
    res["E1"] = (months == ["2024-09", "2024-10", "2024-11", "2024-12", "2025-01"],
                 f"wave months {months[0]}..{months[-1]} ({len(months)}), peak x{d.ratio_to_baseline.max()}")
    q = r("conversion_quarterly")
    flagged = q[q.simpson_flag].quarter.tolist()
    q1 = q[q.quarter == "2025Q1"].iloc[0]
    res["E2"] = (flagged == ["2025Q1"], f"flagged {flagged}; raw {q1.yoy_raw_pts} pts, adjusted {q1.yoy_adj_pts} pts")
    e3 = r("e3_summary").iloc[0]
    res["E3"] = (e3.first_flag_month == "2025-09" and e3.flags_before_sep_2025 == 0,
                 f"first flag {e3.first_flag_month}; Oct-2026 overstatement {e3.overstatement_oct_2026:.1%}")
    auc = r("model_auc").auc_test.tolist()
    res["E4"] = (auc[0] >= 0.93 and 0.65 <= auc[1] <= 0.78, f"AUC with leak {auc[0]}, without {auc[1]}")
    g = r("activation_gap").iloc[0]
    lg = r("activation_logit")
    res["E5"] = (0.55 <= g.adjusted_share_of_raw <= 0.75 and lg.ame_pts.iloc[1] < lg.ame_pts.iloc[0],
                 f"raw {g.raw_gap_pts} pts, segment-adjusted {g.segment_adjusted_gap_pts} pts "
                 f"(logit AME {lg.ame_pts.iloc[0]} -> {lg.ame_pts.iloc[1]})")
    x = r("experiment_readout").set_index("slice")
    res["E6"] = (bool(x.loc["0-49", "significant_positive"]) and 2.5 <= x.loc["0-49", "diff_pts"] <= 5.5
                 and bool(x.loc["50+", "ci_includes_zero"]),
                 f"0-49 {x.loc['0-49', 'diff_pts']} pts [{x.loc['0-49', 'ci_low_pts']}, {x.loc['0-49', 'ci_high_pts']}]; "
                 f"50+ {x.loc['50+', 'diff_pts']} pts")
    i = r("incident_summary").iloc[0]
    res["E7"] = (i.alerted_portals == "P017" and "2026-02-03" <= i.first_alert_week <= "2026-02-16"
                 and i.exposed_inv_change <= -0.6 and i.ticket_ratio_vs_others >= 3 and i.churn_ratio >= 1.5,
                 f"{i.alerted_portals} {i.first_alert_week}..{i.last_alert_week}; invoices {i.exposed_inv_change:.0%}, "
                 f"tickets x{i.ticket_ratio_vs_others}, churn x{i.churn_ratio}")
    e8 = r("e8_summary").iloc[0]
    res["E8"] = (2.3 <= e8.cac_ratio_es_de <= 4 and e8.payback_es > 24,
                 f"CAC ES/DE x{e8.cac_ratio_es_de}, payback ES {e8.payback_es} months")
    f = r("false_signal").set_index("month").loc["2026-02"]
    res["F1"] = (not bool(f.escalate) and abs(f.mom_per_wd) < 0.01,
                 f"raw {f.mom_raw:+.1%}, per working day {f.mom_per_wd:+.1%}, escalated: {bool(f.escalate)}")
    return res


def fingerprint() -> dict:
    fp = {}
    for p in sorted((RAW / "sim").glob("*.csv")):
        b = p.read_bytes()
        fp[p.name] = {"rows": b.count(b"\n") - 1, "sha1": hashlib.sha1(b).hexdigest()[:12]}
    return fp


if __name__ == "__main__":
    truth = pd.read_csv(DATA / "_hidden_truth.csv")
    res = found()
    rows = []
    for t in truth.itertuples():
        ok, detail = res[t.event_id]
        rows.append({"event_id": t.event_id, "description": t.description, "window": f"{t.start}..{t.end}",
                     "entity": t.entity, "expected": t.expected, "found_by_analysis": detail, "match": ok})
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "truth_comparison.csv", index=False)
    (OUT / "sim_fingerprint.json").write_text(json.dumps(fingerprint(), indent=1), encoding="utf-8")
    for row in rows:
        print(("OK  " if row["match"] else "MISS"), row["event_id"], "|", row["found_by_analysis"])
    print(f"{out.match.sum()}/{len(out)} events matched (F1 = false signal not escalated)")
    sys.exit(0 if out.match.all() else 1)
