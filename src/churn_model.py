"""Models that SQL cannot fit, on the tables built by sql/01..09 (re-run in memory, nothing heavy exported):
- E4: 90-day churn model, logistic regression, trained on 2025 snapshots and tested on 2026 snapshots,
  WITH the leaked feature (last ticket category read after the label window) and WITHOUT it (as of snapshot).
- E5: logistic regression paid ~ activated + segment (average marginal effect of activation, raw vs adjusted).
Writes data/output/model_auc.csv and data/output/activation_logit.csv.
Run after src/run_sql.py:  python src/churn_model.py
"""
from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from common import OUT, ROOT

sys.stdout.reconfigure(encoding="utf-8")


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    os.chdir(ROOT)
    con = duckdb.connect()
    for f in sorted((ROOT / "sql").glob("[0-9][0-9]_*.sql")):
        if f.name[:2] <= "09":
            con.execute(f.read_text(encoding="utf-8"))
    feats = con.execute("SELECT * FROM churn_features ORDER BY snapshot, account_id").df()
    trials = con.execute("SELECT trial_id, segment, activated::INT AS activated, paid::INT AS paid "
                         "FROM trial_facts WHERE complete ORDER BY trial_id").df()
    return feats, trials


def design(df: pd.DataFrame, cat_col: str | None) -> pd.DataFrame:
    x = pd.DataFrame({
        "log_mrr": np.log(df.mrr), "tenure": df.tenure_months, "log_inv_4w": np.log1p(df.inv_4w),
        "inv_trend": df.inv_trend.clip(0, 3), "portals": df.portals, "tickets_90d": df.tickets_90d,
        "annual": (df.billing_period == "annual").astype(int), "tier": df.tier})
    x = x.join(pd.get_dummies(df.segment, prefix="seg", drop_first=True, dtype=int))
    if cat_col:
        x = x.join(pd.get_dummies(df[cat_col], prefix="cat", dtype=int))
    return x


def churn_auc(feats: pd.DataFrame) -> pd.DataFrame:
    train = feats.snapshot < pd.Timestamp("2026-01-01")
    y = feats.churn_90d.astype(int)
    rows = []
    for name, col in (("with leaked feature (last ticket category after the label window)", "last_cat_leaky"),
                      ("without it (last ticket category as of the snapshot)", "last_cat_asof"),
                      ("baseline: usage, plan and segment only", None)):
        x = design(feats, col)
        model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
        model.fit(x[train], y[train])
        auc = roc_auc_score(y[~train], model.predict_proba(x[~train])[:, 1])
        rows.append({"model": name, "auc_test": round(auc, 3), "n_train": int(train.sum()),
                     "n_test": int((~train).sum()), "positives_test": int(y[~train].sum())})
    return pd.DataFrame(rows)


def activation_logit(trials: pd.DataFrame) -> pd.DataFrame:
    raw = smf.logit("paid ~ activated", data=trials).fit(disp=0)
    adj = smf.logit("paid ~ activated + C(segment)", data=trials).fit(disp=0)
    out = []
    for name, m in (("raw", raw), ("adjusted for segment", adj)):
        d1, d0 = trials.assign(activated=1), trials.assign(activated=0)
        ame = float((m.predict(d1) - m.predict(d0)).mean())
        out.append({"model": name, "odds_ratio_activated": round(float(np.exp(m.params["activated"])), 3),
                    "ame_pts": round(100 * ame, 2), "n": int(m.nobs)})
    return pd.DataFrame(out)


if __name__ == "__main__":
    feats, trials = load()
    auc = churn_auc(feats)
    auc.to_csv(OUT / "model_auc.csv", index=False)
    al = activation_logit(trials)
    al.to_csv(OUT / "activation_logit.csv", index=False)
    print("AUC:", " | ".join(f"{a:.3f}" for a in auc.auc_test), "; activation AME raw/adjusted:",
          " / ".join(f"{v:.1f}" for v in al.ame_pts))
