"""Simulate five systems of a FICTIONAL invoice-collection SaaS priced on the public GetMyInvoices grid
(marketing, CRM, product, billing, support) plus a legacy KPI report, 2024-01-01 -> 2026-10-31, seed 42.
Nothing here is GetMyInvoices data: "the simulated account base" is fictional and at a fictional scale.

Calibration on public data (data/public/): German trial volume follows the Wikipedia "E-Rechnung" pageview
index (capped at x4), segment weights come from Eurostat enterprise counts (sbs_sc_ovw 2024) times an assumed
trial propensity, conversions happen on working days (Nager.Date national holidays), prices = public grid.

Writes data/raw/sim/*.csv (never pushed, re-created by run_all.py) and data/_hidden_truth.csv (never pushed).
Run:  python src/simulate_revops.py
"""
from __future__ import annotations

import calendar
import sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

from common import DATA, PUBLIC, RAW

sys.stdout.reconfigure(encoding="utf-8")
SIMDIR = RAW / "sim"
rng = np.random.default_rng(42)

START, END = date(2024, 1, 1), date(2026, 10, 31)
BILLING_EXPORT_FROM = date(2023, 1, 1)
SEGS = ["0-9", "10-49", "50-249", "250+"]
PRICES = {"Essential": 19, "Small": 39, "Standard": 59, "Professional": 99, "Advanced": 179, "Business": 499}
TIERS = list(PRICES)
ANNUAL_DISCOUNT = 0.05
PLAN_P = {"0-9": [.45, .35, .15, .05, 0, 0], "10-49": [.10, .25, .30, .25, .10, 0],
          "50-249": [0, 0, .20, .40, .32, .08], "250+": [0, 0, .05, .25, .45, .25]}
ANNUAL_P = {"0-9": .02, "10-49": .04, "50-249": .06, "250+": .08}
VAT_DE = 0.19                       # other EU B2B customers: reverse charge (VAT 0), an assumption
PROPENSITY = {"0-9": 1.0, "10-49": 4.85, "50-249": 14.0, "250+": 28.7}
P_ACT = {"0-9": .20, "10-49": .40, "50-249": .55, "250+": .65}
P_ACT_GUIDED = {"0-9": .52, "10-49": .63}          # E6: guided portal setup lifts activation in 0-49 only
CONV0 = {"0-9": .040, "10-49": .18, "50-249": .25, "250+": .30}   # P(paid | not activated)
CONV1 = {"0-9": .16, "10-49": .36, "50-249": .41, "250+": .454}  # P(paid | activated)
CONV_LIFT_2025 = 1.02               # within-segment conversion slightly UP from 2025 (E2: stable or up)
BASE_TRIALS = {"DE": 950, "AT": 180, "NL": 150, "FR": 130, "ES": 150, "IT": 80}
LAUNCH = {"ES": date(2026, 4, 1), "IT": date(2026, 10, 1)}
CHANNELS = ["paid_search", "paid_social", "partner_tax_advisor", "organic", "referral"]
CH_MIX = {"ES": [.50, .35, .05, .10, 0], "IT": [.45, .35, .05, .15, 0]}
CH_MIX_DEFAULT = [.30, .15, .15, .30, .10]
EXP_START, EXP_END = date(2026, 3, 2), date(2026, 5, 31)
OUT_START, OUT_END = date(2026, 2, 10), date(2026, 3, 5)
BILLING_TOOL_CHANGE = date(2025, 9, 1)
BASE_H = {"0-9": .030, "10-49": .020, "50-249": .014, "250+": .010}   # monthly churn hazard
INV_WEEK = {"0-9": 6, "10-49": 25, "50-249": 80, "250+": 200}         # invoices retrieved per week
N_PORTALS = {"0-9": 3, "10-49": 5, "50-249": 8, "250+": 12}
N_LEGACY = 4000
# marketing economics (per country group): lead rate per click, cost per click, per lead, fixed per day
LEAD_RATE = {"organic": .04, "paid_search": .05, "paid_social": .025, "partner_tax_advisor": .15, "referral": .10}
LEAD_RATE_NEW = {"paid_search": .03, "paid_social": .015}           # ES / IT (new markets)
CPC = {"paid_search": 3.0, "paid_social": 1.4}
CPC_NEW = {"paid_search": 4.6, "paid_social": 2.2}
PER_LEAD = {"partner_tax_advisor": 120.0, "referral": 40.0}
ORGANIC_DAY = {"DE": 900, "AT": 120, "NL": 120, "FR": 120, "ES": 400, "IT": 300}
# market cost level (CPC, commissions, content), calibrated so that German CAC ~ EUR 900 and Spain ~3x
COST_LEVEL = {"DE": 2.15, "AT": 2.15, "NL": 1.5, "FR": 1.5, "ES": 1.15, "IT": 1.15}


def add_months(d: date, k: int) -> date:
    y, m = divmod(d.month - 1 + k, 12)
    y += d.year
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def month_key(d: date) -> str:
    return f"{d.year}-{d.month:02d}"


# ------------------------------------------------------------------ public calibration inputs
pv = pd.read_csv(PUBLIC / "pageviews_erechnung.csv")
ref = pv[(pv.month >= "2024-01") & (pv.month <= "2024-06")].views.mean()
MULT = {m: float(np.clip(v / ref, 1, 4)) for m, v in zip(pv.month, pv.views)}
hol = pd.read_csv(PUBLIC / "public_holidays.csv")
HOL = set(zip(hol.country, hol.date))
ent = pd.read_csv(PUBLIC / "eurostat_enterprises.csv")
ent = ent[ent.year == 2024]
SEG_MAP = {"0-9": "0-9", "10-19": "10-49", "20-49": "10-49", "50-249": "50-249", "GE250": "250+"}
MIX = {}
for c in BASE_TRIALS:
    e = ent[(ent.geo == c) & ent.size_emp.isin(SEG_MAP)].assign(seg=lambda x: x.size_emp.map(SEG_MAP))
    w = e.groupby("seg").value.sum().reindex(SEGS) * pd.Series(PROPENSITY)
    MIX[c] = (w / w.sum()).values


def is_wd(c: str, d: date) -> bool:
    return d.weekday() < 5 and (c, d.isoformat()) not in HOL


def next_wd(c: str, d: date) -> date:
    while not is_wd(c, d):
        d += timedelta(days=1)
    return d


def wave_w(m: str) -> float:
    """Share of the extra (demand-driven) German trials that are micro firms coming in via organic."""
    return 1.0 if "2025-01" <= m <= "2025-03" else 0.6


# ------------------------------------------------------------------ 1. trials (CRM + product onboarding)
cal = []
for c in BASE_TRIALS:
    d = START
    while d <= END:
        if c in LAUNCH and d < LAUNCH[c]:
            d += timedelta(days=1)
            continue
        ms = (d.year - 2024) * 12 + d.month - 1
        ramp = 1.0
        if c in LAUNCH:
            k = (d.year - LAUNCH[c].year) * 12 + d.month - LAUNCH[c].month
            ramp = .6 if k == 0 else (.8 if k == 1 else 1.0)
        f = 1.0 if d.weekday() < 5 else (.35 if d.weekday() == 5 else .30)
        if (c, d.isoformat()) in HOL:
            f = .35
        lam = BASE_TRIALS[c] / 30.44 / 0.807 * 1.005 ** ms * f * ramp
        mult = MULT[month_key(d)] if c == "DE" else 1.0
        cal.append((c, d, rng.poisson(lam), rng.poisson(lam * (mult - 1))))
        d += timedelta(days=1)
cal = pd.DataFrame(cal, columns=["country", "day", "n_base", "n_extra"])
tr = pd.concat([cal.loc[cal.index.repeat(cal.n_base), ["country", "day"]].assign(extra=False),
                cal.loc[cal.index.repeat(cal.n_extra), ["country", "day"]].assign(extra=True)])
tr = tr.sort_values(["day", "country", "extra"], kind="stable").reset_index(drop=True)
n = len(tr)
seg = np.empty(n, dtype=object)
chan = np.empty(n, dtype=object)
for c in BASE_TRIALS:
    idx = np.where(tr.country.values == c)[0]
    seg[idx] = rng.choice(SEGS, size=len(idx), p=MIX[c])
    chan[idx] = rng.choice(CHANNELS, size=len(idx), p=CH_MIX.get(c, CH_MIX_DEFAULT))
ex = np.where(tr.extra.values)[0]
w = np.array([wave_w(month_key(d)) for d in tr.day.values[ex]])
micro = rng.random(len(ex)) < w
seg[ex[micro]] = "0-9"
chan[ex[micro]] = rng.choice(["organic", "paid_search"], size=micro.sum(), p=[.85, .15])
chan[ex[~micro]] = rng.choice(["organic", "paid_search"], size=(~micro).sum(), p=[.6, .4])
tr["segment"], tr["channel"] = seg, chan
tr["trial_id"] = [f"T{i:07d}" for i in range(1, n + 1)]
tr["account_id"] = [f"A{i:06d}" for i in range(N_LEGACY + 1, N_LEGACY + n + 1)]
tr["lead_id"] = [f"L{i:07d}" for i in range(1, n + 1)]
tr["trial_start"] = tr.day
tr["trial_end"] = [d + timedelta(days=14) for d in tr.day]
in_exp = np.array([EXP_START <= d <= EXP_END for d in tr.day])
tr["variant"] = np.where(in_exp, rng.choice(["control", "guided_setup"], size=n), "none")
p_act = np.array([P_ACT_GUIDED.get(s, P_ACT[s]) if v == "guided_setup" else P_ACT[s]
                  for s, v in zip(tr.segment, tr.variant)])
tr["activated"] = rng.random(n) < p_act
p_conv = np.array([CONV1[s] if a else CONV0[s] for s, a in zip(tr.segment, tr.activated)])
p_conv *= np.where(tr.day.values >= date(2025, 1, 1), CONV_LIFT_2025, 1.0)
conv = rng.random(n) < p_conv
lag = rng.choice([0, 1, 2, 3, 4], size=n, p=[.5, .2, .15, .1, .05])
cdate = [next_wd(c, e + timedelta(days=int(k))) for c, e, k in zip(tr.country, tr.trial_end, lag)]
tr["conv_date"] = [d if (cv and d <= END) else None for d, cv in zip(cdate, conv)]
tr["converted"] = tr.conv_date.notna()
# product onboarding: portals connected in week 0 (first 7 days: activation = >= 3) and week 1
wk0 = np.where(tr.activated, 3 + rng.poisson(1.5, n), rng.choice([0, 1, 2], size=n, p=[.35, .4, .25]))
tr["portals_w0"] = wk0
tr["portals_w1"] = wk0 + rng.poisson(0.7, n)
print(f"trials {n:,}  converted {tr.converted.sum():,}  DE share {np.mean(tr.country == 'DE'):.2f}")

# ------------------------------------------------------------------ 2. paid accounts: plan, F1 plant
paid = tr[tr.converted].copy()
paid["tier"] = [rng.choice(6, p=PLAN_P[s]) for s in paid.segment]
paid["billing"] = np.where(rng.random(len(paid)) < paid.segment.map(ANNUAL_P), "annual", "monthly")
wd = pd.read_csv(PUBLIC / "working_days.csv").set_index(["country", "month"]).working_days


def mrr_of(tier: int, billing: str) -> float:
    return round(PRICES[TIERS[tier]] * (1 - ANNUAL_DISCOUNT if billing == "annual" else 1), 2)


def rate(df: pd.DataFrame, m: str) -> float:
    s = df[[month_key(d) == m for d in df.conv_date]]
    mrr = s.apply(lambda r: mrr_of(r.tier, r.billing), axis=1)
    return float(sum(mrr[s.country == c].sum() / wd[(c, m)] for c in s.country.unique()))


# F1 (planted false signal): Feb-2026 new MRR per working day equal to Jan-2026 within 0.4 %
jan = rate(paid, "2026-01")
feb_idx = [i for i, d in zip(paid.index, paid.conv_date) if month_key(d) == "2026-02"]
for _ in range(2000):
    feb = rate(paid, "2026-02")
    if abs(feb / jan - 1) < 0.004:
        break
    up = feb < jan
    cand = [i for i in feb_idx if paid.at[i, "billing"] == "monthly" and (paid.at[i, "tier"] in (0, 1, 2) if up
                                                                           else paid.at[i, "tier"] in (1, 2, 3))]
    i = cand[int(rng.integers(len(cand)))]
    paid.at[i, "tier"] += 1 if up else -1
print(f"F1 plant: new MRR/working day Jan {jan:.1f}  Feb {rate(paid, '2026-02'):.1f}")

legacy = pd.DataFrame({
    "account_id": [f"A{i:06d}" for i in range(1, N_LEGACY + 1)],
    "country": rng.choice(["DE", "AT", "NL", "FR"], size=N_LEGACY, p=[.8, .1, .06, .04]),
    "segment": rng.choice(SEGS, size=N_LEGACY, p=[.35, .38, .18, .09])})
created = [date(2021, 1, 1) + timedelta(days=int(x)) for x in rng.integers(0, 1063, N_LEGACY)]
legacy["created"] = created
legacy["start"] = [d + timedelta(days=14) for d in created]
legacy["tier"] = [rng.choice(6, p=PLAN_P[s]) for s in legacy.segment]
legacy["billing"] = np.where(rng.random(N_LEGACY) < legacy.segment.map(ANNUAL_P), "annual", "monthly")
legacy["activated"] = True
legacy["kind"] = "legacy"
legacy["e"] = rng.normal(0.3, 1, N_LEGACY)

paid = paid.rename(columns={"conv_date": "start", "trial_start": "created"})
paid["kind"] = "trial"
paid["e"] = rng.normal(0, 1, len(paid))
cols = ["account_id", "country", "segment", "created", "start", "tier", "billing", "activated", "kind", "e"]
acc = pd.concat([legacy[cols], paid[cols]], ignore_index=True)

# ------------------------------------------------------------------ 3. portal connections (P017 exposure)
NP = 80
pw = 1 / np.arange(1, NP + 1) ** 0.8
pw[16] = 0
pw = pw / pw.sum() * (1 - .03)
pw[16] = .03
PORTALS = [f"P{i:03d}" for i in range(1, NP + 1)]
tw = tr.set_index("account_id")[["trial_start", "portals_w0", "portals_w1"]]
conn = []
for a, s, st, kind in zip(acc.account_id, acc.segment, acc.start, acc.kind):
    k = max(1, rng.poisson(N_PORTALS[s]))
    if kind == "trial":
        t0, w0, w1 = tw.loc[a]
        k = max(k, int(w1))
        dates = ([t0 + timedelta(days=int(x)) for x in rng.integers(0, 7, int(w0))]
                 + [t0 + timedelta(days=int(x)) for x in rng.integers(7, 14, int(w1 - w0))]
                 + [st + timedelta(days=int(x)) for x in rng.integers(0, 90, k - int(w1))])
    else:
        dates = [st + timedelta(days=int(x)) for x in rng.integers(0, 60, k)]
    for p, d in zip(rng.choice(PORTALS, size=min(k, NP), replace=False, p=pw), dates):
        conn.append((a, p, d))
conn = pd.DataFrame(conn, columns=["account_id", "portal_id", "connected_on"])
p017 = set(conn[(conn.portal_id == "P017") & (conn.connected_on < OUT_START)].account_id)
print(f"connections {len(conn):,}; accounts with P017 before outage {len(p017):,} ({len(p017) / len(acc):.0%})")

# ------------------------------------------------------------------ 4. subscription lifecycle and invoices
subs, invs, churns = [], [], []
for r in acc.itertuples(index=False):
    h = BASE_H[r.segment] * np.exp(-0.35 * r.e) * (0.85 if r.activated else 1) * (0.8 if r.kind == "legacy" else 1)
    tier, billing = int(r.tier), r.billing
    step = 12 if billing == "annual" else 1
    sub_start, k, t, end = r.start, 0, r.start, None
    while t <= END:
        if t >= BILLING_EXPORT_FROM:
            net = mrr_of(tier, billing) * step
            invs.append((r.account_id, t, TIERS[tier], billing, round(net, 2),
                         round(net * VAT_DE, 2) if r.country == "DE" else 0.0))
        k += step
        t_next = add_months(r.start, k)
        if t_next > END:
            break
        if t_next >= START:
            hh = h * (2.3 if (r.account_id in p017 and OUT_START < t_next <= OUT_START + timedelta(days=60)) else 1)
            p_churn = hh if billing == "monthly" else 1 - (1 - 0.6 * hh) ** 12
            if rng.random() < p_churn:
                end = t_next
                churns.append((r.account_id, t_next,
                               "portal_outage" if hh > h and rng.random() < .5 else
                               rng.choice(["price", "low_usage", "switched_tool", "business_closed", "missing_portal",
                                           "other"], p=[.25, .25, .2, .1, .1, .1])))
                break
            pu, pd_ = (.008, .004) if billing == "monthly" else (.08, .04)
            u = rng.random()
            new_tier = tier + 1 if (u < pu and tier < 5) else (tier - 1 if (pu <= u < pu + pd_ and tier > 0) else tier)
            if new_tier != tier:
                subs.append((r.account_id, TIERS[tier], billing, sub_start, t_next, mrr_of(tier, billing)))
                tier, sub_start = new_tier, t_next
        t = t_next
    subs.append((r.account_id, TIERS[tier], billing, sub_start, end, mrr_of(tier, billing)))
subs = pd.DataFrame(subs, columns=["account_id", "plan", "billing_period", "start_date", "end_date", "mrr_true"])
subs = subs.sort_values(["start_date", "account_id"], kind="stable").reset_index(drop=True)
subs["subscription_id"] = [f"S{i:07d}" for i in range(1, len(subs) + 1)]
# E3: new billing tool exports annual subscriptions created from 2025-09-01 with the ANNUAL amount as MRR
bug = (subs.billing_period == "annual") & (subs.start_date >= BILLING_TOOL_CHANGE)
subs["mrr_net"] = np.where(bug, (subs.mrr_true * 12).round(2), subs.mrr_true)
invs = pd.DataFrame(invs, columns=["account_id", "invoice_date", "plan", "billing_period", "amount_net", "vat"])
invs = invs.sort_values(["invoice_date", "account_id"], kind="stable").reset_index(drop=True)
invs["invoice_id"] = [f"INV{i:07d}" for i in range(1, len(invs) + 1)]
# E3 bis: the new tool re-exports ~1.5 % of its invoices twice (same invoice_id)
new_tool = np.where(invs.invoice_date.values >= BILLING_TOOL_CHANGE)[0]
dup = rng.choice(new_tool, size=int(len(new_tool) * .015), replace=False)
invs = pd.concat([invs, invs.iloc[np.sort(dup)]]).sort_values(["invoice_date", "invoice_id"], kind="stable")
churns = pd.DataFrame(churns, columns=["account_id", "churn_date", "reason"])
end_map = dict(zip(churns.account_id, churns.churn_date))
acc["end"] = acc.account_id.map(end_map)
print(f"subscriptions {len(subs):,}  invoices {len(invs):,} ({len(dup)} duplicated)  churn events {len(churns):,}")

# ------------------------------------------------------------------ 5. product weekly + support tickets
D = np.datetime64
acc_i = acc.reset_index(drop=True)
start64 = np.array(acc_i.start.values, dtype="datetime64[D]")
end64 = np.array([D(e) if isinstance(e, date) else D(END) for e in acc_i.end], dtype="datetime64[D]")
end64 = np.minimum(end64, D(END))
anchor = start64.copy()
k0 = np.zeros(len(acc_i), dtype=int)
is_trial = (acc_i.kind == "trial").values
tstart = tw.reindex(acc_i.account_id).trial_start.values
for i in np.where(is_trial)[0]:
    anchor[i] = D(tstart[i])
    k0[i] = max(2, int(np.ceil(((start64[i] - anchor[i]).astype(int) - 6) / 7)))
leg = ~is_trial
anchor[leg] = D(START) + rng.integers(0, 7, leg.sum()).astype("timedelta64[D]")
nweeks = np.maximum(0, ((end64 - anchor).astype(int) // 7) - k0 + 1)
ai = np.repeat(np.arange(len(acc_i)), nweeks)
off = np.arange(len(ai)) - np.repeat(np.cumsum(nweeks) - nweeks, nweeks)
ws = anchor[ai] + ((k0[ai] + off) * 7).astype("timedelta64[D]")
segw = acc_i.segment.values[ai]
ew = acc_i.e.values[ai]
churned = np.array([isinstance(e, date) for e in acc_i.end])[ai]
days_to_churn = (end64[ai] - ws).astype(int)
decline = np.where(churned & (days_to_churn <= 56), 0.75, 1.0)
exposed = np.isin(acc_i.account_id.values, list(p017))[ai]
ov = (np.minimum(ws + 7, D(OUT_END) + 1) - np.maximum(ws, D(OUT_START))).astype(int).clip(0, 7) / 7
outage = np.where(exposed, 1 - 0.8 * ov, 1.0)
lam = pd.Series(segw).map(INV_WEEK).values * np.exp(0.5 * ew) * decline * outage
inv_w = rng.poisson(lam)
# portals connected by the end of each week
cs = conn.sort_values(["account_id", "connected_on"])
cdates = {a: np.array(g.connected_on.values, dtype="datetime64[D]") for a, g in cs.groupby("account_id")}
portals = np.zeros(len(ai), dtype=int)
bounds = np.cumsum(nweeks)
for i, a in enumerate(acc_i.account_id.values):
    lo, hi = bounds[i] - nweeks[i], bounds[i]
    if hi > lo and a in cdates:
        portals[lo:hi] = np.searchsorted(cdates[a], ws[lo:hi] + 6, side="right")
variant = tr.set_index("account_id").variant
var_acc = acc_i.account_id.map(variant).fillna("none").values
pw_paid = pd.DataFrame({"account_id": acc_i.account_id.values[ai], "week_start": ws.astype("datetime64[D]"),
                        "portals_connected": portals, "invoices_retrieved": inv_w,
                        "onboarding_variant": var_acc[ai]})
t_rows = []
for k, col in ((0, "portals_w0"), (1, "portals_w1")):
    t_rows.append(pd.DataFrame({"account_id": tr.account_id, "week_start": [d + timedelta(days=7 * k) for d in tr.day],
                                "portals_connected": tr[col].values,
                                "invoices_retrieved": rng.poisson(tr[col].values * 2.5 + 1),
                                "onboarding_variant": tr.variant.values}))
pw_trial = pd.concat(t_rows)
pw_trial["week_start"] = pd.to_datetime(pw_trial.week_start)
pw_paid["week_start"] = pd.to_datetime(pw_paid.week_start)
product = pd.concat([pw_trial, pw_paid]).sort_values(["week_start", "account_id"], kind="stable")
print(f"product_weekly rows {len(product):,}")

# tickets: base weekly rate on paid weeks, x5 for exposed accounts during the outage
segf = pd.Series(segw).map({"0-9": .8, "10-49": 1.0, "50-249": 1.3, "250+": 1.6}).values
pbase = .03 * segf
has = rng.random(len(ai)) < pbase
cat = rng.choice(["how_to", "billing", "portal_connection", "bug", "feature_request"], size=len(ai),
                 p=[.35, .15, .30, .12, .08])
conn_by_acc = {a: g.portal_id.values for a, g in conn.groupby("account_id")}
tk = []
for j in np.where(has)[0]:
    a = acc_i.account_id.values[ai[j]]
    pid = rng.choice(conn_by_acc[a]) if cat[j] == "portal_connection" and a in conn_by_acc else None
    tk.append((a, (ws[j] + int(rng.integers(0, 7))).astype(object), cat[j], pid))
extra_n = rng.poisson(4 * pbase * ov * 7 / 7) * exposed
for j in np.where(extra_n > 0)[0]:
    a = acc_i.account_id.values[ai[j]]
    lo = max(ws[j], D(OUT_START))
    span = max(1, int((min(ws[j] + 7, D(OUT_END) + 1) - lo).astype(int)))
    for _ in range(int(extra_n[j])):
        tk.append((a, (lo + int(rng.integers(0, span))).astype(object), "portal_connection", "P017"))
for a, d in zip(tr.account_id, tr.day):
    if rng.random() < .06:
        tk.append((a, d + timedelta(days=int(rng.integers(0, 14))), "how_to", None))
for a, d in zip(churns.account_id, churns.churn_date):
    if rng.random() < .25:
        tk.append((a, d - timedelta(days=int(rng.integers(1, 61))), rng.choice(["billing", "how_to"]), None))
    if rng.random() < .92:  # E4: cancellation ticket logged by CS AFTER the cancellation took effect
        td = d + timedelta(days=int(rng.integers(0, 6)))
        if td <= END:
            tk.append((a, td, "cancellation", None))
alive = acc_i[acc_i.end.isna()]
for a, st in zip(alive.account_id, alive.start):
    if rng.random() < .015:
        lo = max(st, START)
        tk.append((a, lo + timedelta(days=int(rng.integers(0, max(1, (END - lo).days)))), "cancellation", None))
tickets = pd.DataFrame(tk, columns=["account_id", "ticket_date", "category", "portal_id"])
tickets = tickets[tickets.ticket_date <= END].sort_values(["ticket_date", "account_id"], kind="stable")
tickets["ticket_id"] = [f"TK{i:07d}" for i in range(1, len(tickets) + 1)]
print(f"tickets {len(tickets):,}")

# ------------------------------------------------------------------ 6. marketing: leads, clicks, spend
xl = tr.sample(frac=.25, random_state=42)[["country", "day", "segment", "channel"]].reset_index(drop=True)
xl["day"] = [d + timedelta(days=int(x)) for d, x in zip(xl.day, rng.integers(-3, 4, len(xl)))]
xl = xl[(xl.day >= START) & (xl.day <= END)]
leads = pd.concat([tr[["lead_id", "country", "day", "segment", "channel"]], xl.assign(lead_id=None)])
leads = leads.sort_values(["day", "country"], kind="stable").reset_index(drop=True)
na = leads.lead_id.isna()
leads.loc[na, "lead_id"] = [f"L{i:07d}" for i in range(n + 1, n + 1 + na.sum())]
raw = leads.country.copy()
u = rng.random(len(leads))
raw[(leads.country == "DE") & (u < .02)] = "GER"
raw[(leads.country == "DE") & (u >= .02) & (u < .04)] = "Deutschland"
raw[(leads.country == "DE") & (u >= .04) & (u < .05)] = "de "
raw[(leads.country == "AT") & (u < .03)] = "Österreich"
raw[(leads.country == "ES") & (u < .03)] = "España"
leads["country_raw"] = raw
dupl = leads.sample(frac=.015, random_state=7)
crm_leads = pd.concat([leads, dupl]).sort_values(["day", "lead_id"], kind="stable")
crm_leads = crm_leads.rename(columns={"day": "lead_date"})[["lead_id", "lead_date", "country_raw", "channel", "segment"]]

lc = leads.groupby(["day", "country", "channel"]).size().rename("leads")
grid = pd.MultiIndex.from_product([pd.date_range(START, END).date, list(BASE_TRIALS), CHANNELS],
                                  names=["day", "country", "channel"]).to_frame(index=False)
grid = grid[[not (c in LAUNCH and d < LAUNCH[c]) for d, c in zip(grid.day, grid.country)]]
grid = grid[~((grid.country.isin(["ES", "IT"])) & (grid.channel == "referral"))]
grid = grid.merge(lc.reset_index(), how="left").fillna({"leads": 0})
new = grid.country.isin(LAUNCH)
lr = np.array([LEAD_RATE_NEW.get(ch, LEAD_RATE[ch]) if nw else LEAD_RATE[ch] for ch, nw in zip(grid.channel, new)])
grid["clicks"] = rng.poisson((grid.leads + .5) / lr)
cpc = np.array([(CPC_NEW if nw else CPC).get(ch, 0) for ch, nw in zip(grid.channel, new)])
per_lead = grid.channel.map(PER_LEAD).fillna(0).values
fixed = np.where(grid.channel == "organic", grid.country.map(ORGANIC_DAY), 0)
grid["spend_eur"] = ((grid.clicks * cpc * rng.normal(1, .05, len(grid)) + grid.leads * per_lead + fixed)
                     * grid.country.map(COST_LEVEL)).round(2)
marketing = grid.rename(columns={"day": "spend_date"})[["spend_date", "country", "channel", "spend_eur", "clicks"]]

# ------------------------------------------------------------------ 7. CRM tables (flags with noise)
cf = tr.converted.values.copy()
flip = rng.random(n)
crm_flag = np.where(cf, flip >= .01, flip < .008).astype(int)
crm_trials = pd.DataFrame({"trial_id": tr.trial_id, "account_id": tr.account_id, "lead_id": tr.lead_id,
                           "trial_start": tr.trial_start, "trial_end": tr.trial_end, "converted_flag": crm_flag})
crm_accounts = pd.concat([
    legacy[["account_id", "created", "country", "segment"]],
    tr[["account_id", "trial_start", "country", "segment"]].rename(columns={"trial_start": "created"})])
crm_accounts = crm_accounts.rename(columns={"created": "created_date"})

# ------------------------------------------------------------------ 8. legacy KPI report (3 planted defects)
FAR = date(2100, 1, 1)
months = pd.period_range("2024-01", "2026-10", freq="M")
mk = marketing.assign(m=[month_key(d) for d in marketing.spend_date]).groupby("m").clicks.sum()
tm = crm_trials.assign(m=[month_key(d) for d in crm_trials.trial_start]).groupby("m").size()
pm = crm_trials[crm_trials.converted_flag == 1].assign(m=[month_key(d) for d in
                                                            crm_trials[crm_trials.converted_flag == 1].trial_end])
pm = pm.groupby("m").size()
country = dict(zip(crm_accounts.account_id, crm_accounts.country))
sub_c = subs.assign(vat=np.where(subs.account_id.map(country) == "DE", 1 + VAT_DE, 1.0))
rows = []
for p in months:
    m = str(p)
    me = date(p.year, p.month, calendar.monthrange(p.year, p.month)[1])
    ms_ = date(p.year, p.month, 1)
    act = sub_c[(sub_c.start_date <= me) & (sub_c.end_date.fillna(FAR) > me)]
    act_start = acc[(acc.start < ms_) & (acc.end.fillna(FAR) >= ms_)]
    ch = churns[[month_key(d) == m for d in churns.churn_date]]
    rows += [(m, "marketing", "visits", float(mk.get(m, 0)), "Website visits"),
             (m, "marketing", "conversion_rate", round(pm.get(m, 0) / mk.get(m, 1), 5), "Conversion rate"),
             (m, "sales", "trials", float(tm.get(m, 0)), "Trials started"),
             (m, "sales", "new_customers", float(pm.get(m, 0)), "New paying customers"),
             (m, "sales", "conversion_rate", round(pm.get(m, 0) / tm.get(m, 1), 5), "Conversion rate"),
             (m, "finance", "mrr_eur", round(float((act.mrr_net * act.vat).sum()), 2), "MRR (EUR)"),
             (m, "finance", "churn_rate", round(len(ch) / max(1, len(act_start)), 5), "MRR churn rate")]
legacy_report = pd.DataFrame(rows, columns=["month", "section", "metric", "value", "label"])

# ------------------------------------------------------------------ 9. write
SIMDIR.mkdir(parents=True, exist_ok=True)
outs = {"marketing_spend": marketing, "crm_leads": crm_leads, "crm_trials": crm_trials,
        "crm_accounts": crm_accounts, "product_weekly": product, "portal_connections": conn,
        "billing_invoices": invs[["invoice_id", "account_id", "invoice_date", "plan", "billing_period",
                                  "amount_net", "vat"]],
        "subscriptions": subs[["subscription_id", "account_id", "plan", "billing_period", "start_date",
                               "end_date", "mrr_net"]],
        "support_tickets": tickets[["ticket_id", "account_id", "ticket_date", "category", "portal_id"]],
        "churn_events": churns, "legacy_kpi_report": legacy_report}
for name, df in outs.items():
    df.to_csv(SIMDIR / f"{name}.csv", index=False, date_format="%Y-%m-%d")
truth = pd.DataFrame([
    ("E1", "e-invoicing demand wave: DE trials x3-x4 vs H1-2024 baseline, mostly 0-9 via organic",
     "2024-09", "2025-01", "DE", "months with DE trials per working day >= 3x baseline", "2024-09..2025-01"),
    ("E2", "Simpson: raw trial-to-paid conversion down ~6 pts YoY in Q1 2025, flat or up in every segment",
     "2025-01", "2025-03", "all", "quarter flagged (raw YoY <= -4.5 pts, mix-adjusted YoY >= -0.5)", "2025Q1"),
    ("E3", "billing export: annual plans booked with MRR = annual amount + duplicated invoice ids",
     "2025-09", "2026-10", "all", "first month with subscription/invoice MRR gap > 2 %", "2025-09"),
    ("E4", "leakage: cancellation ticket logged after churn; AUC ~0.97 with it, ~0.72 without",
     "2024-01", "2026-10", "churn model", "AUC with / without leaked feature", "0.97 / 0.72"),
    ("E5", ">= 3 portals in 7 days: raw conversion gap inflated by company size",
     "2024-01", "2026-10", "trials", "segment-adjusted gap / raw gap", "0.55-0.75"),
    ("E6", "A/B guided portal setup e-mail: +4 pts conversion in 0-9 and 10-49, null in 50+",
     "2026-03-02", "2026-05-31", "trials 0-49", "difference in conversion (pts)", "+4 (0-49), 0 (50+)"),
    ("E7", "Portal P017 outage: invoices -80 %, tickets x5, 60-day churn x2 for exposed accounts",
     "2026-02-10", "2026-03-05", "P017", "invoice drop / ticket ratio / churn ratio", "-80 % / x5 / x2"),
    ("E8", "Spain launch: CAC ~3x Germany, payback > 24 months",
     "2026-04", "2026-10", "ES", "CAC ES / CAC DE ; payback ES (months)", "~3 ; > 24"),
    ("F1", "false signal: Feb-2026 new MRR dip vs Jan is a working-day effect (per working day < 1 %)",
     "2026-02", "2026-02", "all", "escalated?", "no"),
], columns=["event_id", "description", "start", "end", "entity", "metric", "expected"])
truth.to_csv(DATA / "_hidden_truth.csv", index=False)
print("wrote", len(outs), "tables to data/raw/sim/ and data/_hidden_truth.csv")
