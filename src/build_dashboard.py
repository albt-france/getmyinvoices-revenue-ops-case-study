"""Build site/dashboard/index.html (5 tabs, self-contained) with dash_kit.
Run from the repository root:  python src/build_dashboard.py
Every chart card carries a PUBLIC DATA / SIMULATED / PUBLIC + SIMULATED / ILLUSTRATIVE tag.
Reads data/output/*.csv, data/output/key_numbers.json and outputs/dq_status.json only (no recalculation).
"""
from __future__ import annotations

import json
import re

import pandas as pd

from common import OUT, ROOT, TITLE, key_numbers
from dash_kit import build

K = key_numbers()
SIMT = "SIMULATED, fictional scale"


def rd(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{name}.csv")


def rec(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records"))


def card(title: str, tag: str, body: str = "", note: str = "", plot: str = "", wide: bool = False) -> str:
    lab = {"pub": "PUBLIC DATA", "sim": SIMT, "mix": "PUBLIC + SIMULATED", "ill": "ILLUSTRATIVE"}[tag]
    p = f'<div id="{plot}" class="plot"></div>' if plot else ""
    n = f"<p>{note}</p>" if note else ""
    st = ' style="grid-column:1/-1"' if wide else ""
    return f'<div class="card"{st}><h2>{title} <span class="tag {tag}">{lab}</span></h2>{body}{p}{n}</div>'


def table(df: pd.DataFrame) -> str:
    head = "".join(f"<th>{c}</th>" for c in df.columns)
    rows = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in r) + "</tr>" for r in df.astype(str).values)
    return f'<div class="scroll"><table><tr>{head}</tr>{rows}</table></div>'


def grid(*cards: str) -> str:
    return f'<div class="grid">{"".join(cards)}</div>'


# ------------------------------------------------------------------ data
funnel = rd("funnel_monthly")
seg = rd("trials_segment_monthly").groupby(["month", "segment"], as_index=False)[["trials"]].sum()
demand = rd("demand_vs_trials")[["month", "trials_per_wd", "pageviews", "wave_flag"]]
convq = rd("conversion_quarterly")
segq = rd("conversion_segment_quarterly")[["quarter", "segment", "conv", "trials"]]
recon = rd("mrr_reconciliation")[["month", "mrr_reported", "mrr_subs_fixed", "mrr_invoices", "gap_reported_vs_invoices", "flag"]]
bridge = rd("mrr_bridge")[["month", "new_mrr", "expansion_mrr", "contraction_mrr", "churned_mrr", "end_mrr"]]
nrr = rd("nrr_grr")
country = rd("mrr_by_country").groupby(["month", "country"], as_index=False)["mrr"].sum()
cohort = rd("cohort_retention")[["cohort", "months_since", "revenue_retention", "accounts"]]
act_seg = rd("activation_segment")
auc = rd("model_auc")
inc = rd("incident_impact")
alerts = rd("portal_alerts")
ab = rd("experiment_readout")
srm = rd("experiment_srm").iloc[0]
cac = rd("cac_launch")
cacm = rd("cac_country_monthly")
cacm = cacm[cacm.country.isin(["DE", "ES"])][["month", "country", "cac"]]
impact = rd("impact_estimates")
legacy = rd("legacy_audit")[["month", "legacy_mrr", "mrr_reported", "mrr_net_reconciled"]]
fsig = rd("false_signal")
dq = json.loads((ROOT / "outputs" / "dq_status.json").read_text(encoding="utf-8"))
corr = rd("trials_pageviews_corr")

data = {"funnel": rec(funnel), "seg": rec(seg), "demand": rec(demand), "convq": rec(convq), "segq": rec(segq),
        "recon": rec(recon), "bridge": rec(bridge), "nrr": rec(nrr), "country": rec(country), "cohort": rec(cohort),
        "actseg": rec(act_seg), "auc": rec(auc), "inc": rec(inc), "ab": rec(ab), "cac": rec(cac[cac.country != "IT"]), "cacm": rec(cacm),
        "legacy": rec(legacy), "fsig": rec(fsig)}

# ------------------------------------------------------------------ tables
dq_tab = pd.DataFrame([{"Check": c["check_id"], "Rule": c["check_name"], "Severity": c["severity"],
                        "Bad rows (raw)": f'{c["n_bad_raw"]:,}', "Raw": c["status_raw"].upper(),
                        "After fix": c["status_fixed"].upper()} for c in dq["checks"]])
leg_tab = rd("legacy_defects")[["defect", "issue", "fix"]].rename(columns={"defect": "Defect", "issue": "What the old report did", "fix": "Correction"})
imp_tab = pd.DataFrame({
    "Action": impact.action,
    "Impact (central, range)": [f"€{c:,.0f} ({'one figure' if lo == hi else f'€{lo:,.0f}-€{hi:,.0f}'})" for c, lo, hi in zip(impact.central, impact.low, impact.high)],
    "Unit": impact.unit,
    "Effort": impact.effort.str.split(" \\(").str[0],
    "Data confidence": impact.data_confidence.str.split(":").str[0],
    "Success metric · threshold": impact.success_metric + " · " + impact.decision_threshold})
ab_tab = ab[["slice", "n_control", "n_treatment", "conv_control", "conv_treatment", "diff_pts", "ci_low_pts", "ci_high_pts"]].copy()
for c in ["conv_control", "conv_treatment"]:
    ab_tab[c] = (ab_tab[c] * 100).round(1).astype(str) + "%"
ab_tab["95% CI (pts)"] = ab_tab.apply(lambda r: f"[{r.ci_low_pts:+.1f}, {r.ci_high_pts:+.1f}]", axis=1)
ab_tab["diff_pts"] = ab_tab.diff_pts.map(lambda v: f"{v:+.1f}")
ab_tab = ab_tab.drop(columns=["ci_low_pts", "ci_high_pts"]).rename(columns={"slice": "Staff", "n_control": "n control", "n_treatment": "n treated",
                                                                             "conv_control": "Conv. control", "conv_treatment": "Conv. treated", "diff_pts": "Diff (pts)"})
alert_tab = alerts.rename(columns={"week": "Week", "portal_id": "Portal", "tickets": "Tickets", "baseline": "8-week median", "ratio": "Ratio"})

md = (ROOT / "docs" / "metric_dictionary.md").read_text(encoding="utf-8")
dic_rows = []
for line in md.splitlines():
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) >= 7 and cells[0].isdigit():
        clean = lambda s: re.sub(r"[*`]", "", s)  # noqa: E731
        dic_rows.append({"Metric": clean(cells[1]), "Definition": clean(cells[2]), "Owner": clean(cells[5])})
dic_tab = pd.DataFrame(dic_rows)

# ------------------------------------------------------------------ tabs
kpis = "".join(f'<div class="card"><h2>{t} <span class="tag sim">SIMULATED</span></h2><div class="big">{v}</div><p>{p}</p></div>' for t, v, p in [
    ("Conversion at constant mix, Q1 2025 vs Q1 2024", K["conv_adj_yoy_q1_2025"], f'Raw: {K["conv_raw_yoy_q1_2025"]} ({K["conv_raw_q1_2024"]} → {K["conv_raw_q1_2025"]}); micro firms {K["micro_share_q1_2024"]} → {K["micro_share_q1_2025"]} of trials.'),
    ("Reported MRR overstated, Oct 2026", K["mrr_overstatement_oct_2026"], f'{K["mrr_reported_oct_2026"]} reported vs {K["mrr_reconciled_oct_2026"]} reconciled: annual plans booked as monthly since Sep 2025.'),
    ("Guided-setup e-mail, 0-49 staff (A/B)", K["ab_effect_0_49"], f'95% CI {K["ab_ci_0_49"]}; 50+ staff: {K["ab_effect_50_plus"]} (CI includes 0).'),
    ("Spain CAC payback", K["payback_es"], f'Germany {K["payback_de"]}; CAC {K["cac_es"]} vs {K["cac_de"]} ({K["cac_ratio_es_de"]}).')])

sel = ('<p>Country <select id="f_country"><option>All</option>' + "".join(f"<option>{c}</option>" for c in sorted(funnel.country.unique()))
       + '</select> · Channel <select id="f_channel"><option>All</option>' + "".join(f"<option>{c}</option>" for c in sorted(funnel.channel.unique())) + "</select></p>")
c_micro = corr[corr.segment == "0-9"].iloc[0]

t1 = f'<div class="kpis">{kpis}</div>' + grid(
    card("Funnel, Jan 2024 to Oct 2026: visits → leads → trials → activated → paid", "sim", sel,
         "Visits = paid and organic clicks; activated = ≥ 3 portals connected in the first 7 days; paid = billing truth (trial end + 10 days). Log scale.", "p_funnel"),
    card(f"German trials per working day rose {K['wave_peak_ratio']} as interest in “E-Rechnung” peaked", "mix", "",
         f"Bars: simulated German trials per working day. Line: real de.wikipedia pageviews of “E-Rechnung” (Wikimedia API, peak {K['pageviews_peak']} in Jan 2025). Micro-firm trials correlate {c_micro.corr_trials_pageviews:.2f} with pageviews. Shaded: months ≥ 3x the H1-2024 baseline.", "p_demand"),
    card(f"Raw conversion fell {K['conv_raw_yoy_q1_2025']} in Q1 2025; at the 2024 segment mix it moved {K['conv_adj_yoy_q1_2025']}", "sim", "",
         "Mix-adjusted = each segment's conversion weighted by the 2024 segment mix (direct standardisation). Dotted line: share of trials from 0-9 staff firms (right axis).", "p_conv"),
    card("Total and each segment in one chart (Simpson check)", "sim", "",
         "In Q1 2025 the 0-9, 10-49 and 50-249 segments were flat or up year on year; 250+ was -4.5 pts on 298 trials (standard error 4.3 pts), within noise. The total fell because the mix moved to micro firms.", "p_segq"),
    card(f"The wave was micro firms: {K['micro_share_q1_2024']} → {K['micro_share_q1_2025']} of trials (Q1 2024 → Q1 2025)", "sim", "", "Trials per month by company size, all countries.", "p_mix"))

t2 = grid(
    card(f"Reported MRR is {K['mrr_overstatement_oct_2026']} above the reconciled figure (Oct 2026)", "sim", "",
         f"Reported = subscription export. Reconciled = subscriptions with annual MRR = annual price / 12, matched to invoices. Shaded: since the new billing tool (2025-09-01). Over-statement {K['mrr_overstatement_eur']} in Oct 2026; {K['dup_invoices']} duplicated invoice ids.", "p_recon"),
    card("Gap between reported and invoice MRR, with the 2% alert line", "sim", "",
         "The reconciliation rule (sql/07) flags every month above 2%: none before 2025-09, every month since. After the fix the gap is 0.", "p_gap"),
    card("MRR bridge (reconciled): new, expansion, contraction, churn", "sim", "", "Monthly movements in EUR, net of VAT. Line: closing MRR (right axis).", "p_bridge"),
    card(f"12-month NRR {K['nrr_oct_2026']} and GRR {K['grr_oct_2026']} (Oct 2026)", "sim", "",
         "Base = accounts active 12 months earlier; GRR caps each account at its starting MRR.", "p_nrr"),
    card("Reconciled MRR by country", "sim", "", "Spain from Apr 2026, Italy from Oct 2026 (simulated launches, timed on the real job posts).", "p_country"))

t3 = grid(
    card("Revenue retention by trial cohort (quarter of first payment)", "sim", "", "Share of the cohort's first-month MRR still billed n months later (expansion included).", "p_cohort"),
    card(f"Activated trials convert more at every size, but only {K['activation_adj_gap']} of the {K['activation_raw_gap']} gap survives a size control", "sim", "",
         f"Raw gap = activated vs not. Size-adjusted = gap within each size segment, weighted by segment (a logistic model with segment gives 13.7 pts). A/B (Wald) = conversion gain per extra activation from the randomised e-mail: {K['ab_wald_per_activation']}.", "p_actgap"),
    card("Conversion by segment, activated vs not", "sim", "", "Larger firms both activate more and convert more: part of the raw gap is size, not setup.", "p_actseg"),
    card(f"Portal P017 outage: invoices {K['p017_invoice_drop']}, tickets {K['p017_ticket_ratio']}, 60-day churn {K['p017_churn_ratio']}", "sim", table(alert_tab),
         f"Only alert of the weekly rule (tickets ≥ 4x the 8-week median and ≥ 20). Excess churn {K['p017_excess_churn_mrr']} MRR. Chart: exposed vs other accounts.", "p_inc"),
    card(f"Churn model AUC {K['auc_with_leak']} with a leaked field, {K['auc_without_leak']} without", "sim", "",
         "The 'last ticket category' was read after churn (cancellation tickets are logged 0-5 days after it). Dated correctly, it adds nothing to usage and plan.", "p_auc"))

t4 = grid(
    card(f"Guided portal setup e-mail: {K['ab_effect_0_49']} for 0-49 staff, {K['ab_effect_50_plus']} for 50+", "sim", "",
         f"Difference in trial-to-paid (treated - control), 95% CI. Test 2026-03-02 → 2026-05-31, 50/50; sample-ratio check chi² {srm.chi2:.2f} (no mismatch).", "p_ab"),
    card("A/B readout by slice", "sim", table(ab_tab), "Decision: extend to 0-49 staff only; keep a 10% holdout to measure it."),
    card(f"Spain: CAC {K['cac_es']} ({K['cac_ratio_es_de']} Germany), payback {K['payback_es']}", "sim", "",
         "Launch windows: DE whole period, ES from Apr 2026. Italy (from Oct 2026, 5 accounts) is left out: not readable. Payback = CAC / (new-account ARPA × 80% gross margin, assumption).", "p_cac"),
    card("Monthly CAC, Germany vs Spain", "sim", "", "Marketing spend / new paying accounts, same month.", "p_cacm"),
    card(f"Priorities: impact × effort × data confidence (MRR at stake {K['mrr_at_stake']} = A1 + A3)", "sim", table(imp_tab),
         "A2 is a reporting error, not revenue: it is excluded from the MRR at stake. Ranges and thresholds in docs/impact_and_prioritisation.md.", wide=True))

t5 = grid(
    card(f"Data-quality checks: raw export {dq['overall_raw'].upper()}, after fix {dq['overall_fixed'].upper()}", "sim", table(dq_tab),
         "src/dq_monitor.py re-runs the checks and exits with code 1 on the raw export (critical: " + ", ".join(dq["critical_failures_raw"]) + ") and 0 after the fix. It replaces a manual monthly check."),
    card(f"The old KPI report had 3 defects; its MRR was {K['legacy_mrr_overstatement_oct_2026']} too high in Oct 2026", "sim", "", "Legacy = gross of VAT and raw export; reported = raw export, net of VAT; reconciled = corrected.", "p_legacy"),
    card("Legacy report defects and corrections", "sim", table(leg_tab),
         f"Logo churn {K['logo_churn_avg']} a month vs revenue churn {K['revenue_churn_avg']} (average): the old 'MRR churn' was logo churn."),
    card(f"February 2026: new MRR {K['f1_raw_mom']} raw, {K['f1_per_wd_mom']} per working day: not escalated", "sim", "",
         f"Bars: new MRR per German working day (Nager.Date holidays). Line: control limit (trailing 6-month mean - 2 SD). The raw -3% rule fired {K['f1_raw_alerts']} times in 33 months; the per-working-day rule escalated {K['f1_escalations']} (Feb 2025, end of the demand wave).", "p_f1"),
    card("Metric dictionary (summary)", "sim", table(dic_tab), "Full definitions, SQL and pitfalls in docs/metric_dictionary.md."))

tabs = [("1 · Funnel", t1), ("2 · Revenue", t2), ("3 · Retention & drivers", t3), ("4 · Changes & priorities", t4), ("5 · Metric health", t5)]

js = r"""
const SEG = ['0-9','10-49','50-249','250+'], SC = [C.a, C.org, C.vio, C.yel];
const pct = {tickformat:'.0%'}, eur = {tickprefix:'€', separatethousands:true};
const by = (arr, k) => arr.reduce((m, r) => ((m[r[k]] = m[r[k]] || []).push(r), m), {});
const shadeE3 = [{type:'rect', xref:'x', yref:'paper', x0:'2025-08-15', x1:'2026-10-31', y0:0, y1:1, fillcolor:C.bad, opacity:0.08, line:{width:0}}];
// ---- tab 1
function drawFunnel() {
  const c = document.getElementById('f_country').value, ch = document.getElementById('f_channel').value;
  const f = D.funnel.filter(r => (c==='All' || r.country===c) && (ch==='All' || r.channel===ch));
  const st = ['visits','leads','trials','activated','paid'], v = st.map(s => f.reduce((a, r) => a + (r[s]||0), 0));
  Plotly.newPlot('p_funnel', [{type:'bar', x:st, y:v, marker:{color:[C.grey, C.grey, C.a, C.vio, C.ok]}, text:v.map(x=>fmt(x)), textposition:'outside', cliponaxis:false}],
    layout({yaxis:{type:'log', title:'count (log)'}}), cfg);
}
P('p_funnel', [], {});
Q.t1[Q.t1.length-1] = drawFunnel;
['f_country','f_channel'].forEach(id => document.getElementById(id).onchange = drawFunnel);
const wave = D.demand.filter(r => r.wave_flag);
P('p_demand', [
  {type:'bar', x:D.demand.map(r=>r.month), y:D.demand.map(r=>r.trials_per_wd), name:'DE trials / working day (simulated)', marker:{color:C.a}},
  {type:'scatter', x:D.demand.map(r=>r.month), y:D.demand.map(r=>r.pageviews), name:'“E-Rechnung” pageviews (real)', yaxis:'y2', line:{color:C.org, width:2}}],
  {margin:{l:50,r:55,t:10,b:45}, yaxis:{title:'trials per working day'}, yaxis2:{overlaying:'y', side:'right', title:'pageviews', showgrid:false},
   shapes: wave.length ? [{type:'rect', xref:'x', yref:'paper', x0:wave[0].month, x1:wave[wave.length-1].month, y0:0, y1:1, fillcolor:C.org, opacity:0.1, line:{width:0}}] : []});
P('p_conv', [
  {type:'scatter', mode:'lines+markers', x:D.convq.map(r=>r.quarter), y:D.convq.map(r=>r.raw_conv), name:'raw', line:{color:C.bad}},
  {type:'scatter', mode:'lines+markers', x:D.convq.map(r=>r.quarter), y:D.convq.map(r=>r.adj_conv), name:'at 2024 mix', line:{color:C.a}},
  {type:'scatter', mode:'lines', x:D.convq.map(r=>r.quarter), y:D.convq.map(r=>r.micro_share), name:'0-9 share of trials', yaxis:'y2', line:{color:C.grey, dash:'dot'}}],
  {margin:{l:50,r:45,t:10,b:60}, yaxis:Object.assign({title:'trial-to-paid'}, pct), yaxis2:Object.assign({overlaying:'y', side:'right', showgrid:false, range:[0,1]}, pct)});
const sq = by(D.segq, 'segment');
P('p_segq', SEG.map((s, i) => ({type:'scatter', mode:'lines+markers', x:sq[s].map(r=>r.quarter), y:sq[s].map(r=>r.conv), name:s, line:{color:SC[i]}}))
  .concat([{type:'scatter', mode:'lines', x:D.convq.map(r=>r.quarter), y:D.convq.map(r=>r.raw_conv), name:'total', line:{color:css('--ink'), width:3, dash:'dash'}}]),
  {yaxis:Object.assign({title:'trial-to-paid'}, pct)});
const sm = by(D.seg, 'segment');
P('p_mix', SEG.map((s, i) => ({type:'bar', x:sm[s].map(r=>r.month), y:sm[s].map(r=>r.trials), name:s, marker:{color:SC[i]}})), {barmode:'stack', yaxis:{title:'trials'}});
// ---- tab 2
P('p_recon', [
  {type:'scatter', x:D.recon.map(r=>r.month), y:D.recon.map(r=>r.mrr_reported), name:'reported (export)', line:{color:C.bad, width:2}},
  {type:'scatter', x:D.recon.map(r=>r.month), y:D.recon.map(r=>r.mrr_subs_fixed), name:'reconciled', line:{color:C.a, width:3}},
  {type:'scatter', x:D.recon.map(r=>r.month), y:D.recon.map(r=>r.mrr_invoices), name:'from invoices', line:{color:C.ok, dash:'dot'}}],
  {yaxis:Object.assign({title:'MRR (EUR, net of VAT)'}, eur), shapes:shadeE3});
P('p_gap', [{type:'bar', x:D.recon.map(r=>r.month), y:D.recon.map(r=>r.gap_reported_vs_invoices), marker:{color:D.recon.map(r=>r.flag ? C.bad : C.grey)}, name:'gap'}],
  {yaxis:Object.assign({title:'reported vs invoices'}, pct), shapes:[{type:'line', xref:'paper', x0:0, x1:1, y0:0.02, y1:0.02, line:{color:C.bad, dash:'dash'}}]});
P('p_bridge', [
  {type:'bar', x:D.bridge.map(r=>r.month), y:D.bridge.map(r=>r.new_mrr), name:'new', marker:{color:C.a}},
  {type:'bar', x:D.bridge.map(r=>r.month), y:D.bridge.map(r=>r.expansion_mrr), name:'expansion', marker:{color:C.ok}},
  {type:'bar', x:D.bridge.map(r=>r.month), y:D.bridge.map(r=>-Math.abs(r.contraction_mrr)), name:'contraction', marker:{color:C.yel}},
  {type:'bar', x:D.bridge.map(r=>r.month), y:D.bridge.map(r=>-Math.abs(r.churned_mrr)), name:'churn', marker:{color:C.bad}},
  {type:'scatter', x:D.bridge.map(r=>r.month), y:D.bridge.map(r=>r.end_mrr), name:'closing MRR', yaxis:'y2', line:{color:css('--ink')}}],
  {barmode:'relative', margin:{l:60,r:65,t:10,b:45}, yaxis:Object.assign({title:'monthly movement (EUR)'}, eur), yaxis2:Object.assign({overlaying:'y', side:'right', showgrid:false}, eur)});
P('p_nrr', [
  {type:'scatter', x:D.nrr.map(r=>r.month), y:D.nrr.map(r=>r.nrr), name:'NRR', line:{color:C.a, width:2}},
  {type:'scatter', x:D.nrr.map(r=>r.month), y:D.nrr.map(r=>r.grr), name:'GRR', line:{color:C.org, width:2}}],
  {yaxis:Object.assign({title:'12-month retention'}, pct)});
const cm = by(D.country, 'country'), CC = {DE:C.a, AT:C.org, NL:C.vio, FR:C.yel, ES:C.bad, IT:C.ok};
P('p_country', Object.keys(CC).filter(c => cm[c]).map(c => ({type:'scatter', stackgroup:'one', x:cm[c].map(r=>r.month), y:cm[c].map(r=>r.mrr), name:c, line:{color:CC[c], width:0.5}})),
  {yaxis:Object.assign({title:'MRR (EUR)'}, eur)});
// ---- tab 3
const co = by(D.cohort, 'cohort'), cks = Object.keys(co).sort(), mx = Math.max(...D.cohort.map(r=>r.months_since));
P('p_cohort', [{type:'heatmap', x:[...Array(mx+1).keys()], y:cks, z:cks.map(k => [...Array(mx+1).keys()].map(m => { const r = co[k].find(x=>x.months_since===m); return r ? r.revenue_retention : null; })),
  colorscale:[[0, C.bad], [0.5, C.yel], [1, C.a]], zmin:0.5, zmax:1.1, colorbar:{tickformat:'.0%'}, hovertemplate:'cohort %{y}, month %{x}: %{z:.1%}<extra></extra>'}],
  {xaxis:{title:'months since first payment'}, yaxis:{autorange:'reversed'}});
P('p_actgap', [{type:'bar', x:['raw gap', 'size-adjusted', 'A/B (Wald)'], y:[%RAW%, %ADJ%, %WALD%], marker:{color:[C.grey, C.a, C.ok]}, text:['%RAWS%','%ADJS%','%WALDS%'], textposition:'outside', cliponaxis:false}],
  {yaxis:{title:'conversion gap (pts)', range:[0, 26]}});
const as = by(D.actseg, 'activated');
P('p_actseg', [false, true].map(a => ({type:'bar', x:SEG, y:SEG.map(s => (as[a].find(r=>r.segment===s)||{}).conv), name: a ? 'activated' : 'not activated', marker:{color: a ? C.a : C.grey}})),
  {yaxis:Object.assign({title:'trial-to-paid'}, pct)});
const ex = D.inc.find(r=>r.exposed), ot = D.inc.find(r=>!r.exposed);
P('p_inc', [
  {type:'bar', x:['invoices / week (before)', 'invoices / week (during)', 'tickets / 100 acc. (during)', '60-day churn %'], y:[ex.inv_per_week_pre, ex.inv_per_week_during, ex.tickets_per_100_accounts_week_during, ex.churn_60d*100], name:'P017 users', marker:{color:C.bad}},
  {type:'bar', x:['invoices / week (before)', 'invoices / week (during)', 'tickets / 100 acc. (during)', '60-day churn %'], y:[ot.inv_per_week_pre, ot.inv_per_week_during, ot.tickets_per_100_accounts_week_during, ot.churn_60d*100], name:'other accounts', marker:{color:C.grey}}],
  {yaxis:{title:'value'}});
P('p_auc', [{type:'bar', orientation:'h', y:['with leaked field', 'field dated correctly', 'usage, plan, segment'], x:D.auc.map(r=>r.auc_test), marker:{color:[C.bad, C.a, C.grey]}, text:D.auc.map(r=>r.auc_test.toFixed(2)), textposition:'outside', cliponaxis:false}],
  {xaxis:{title:'test AUC', range:[0.5, 1]}, yaxis:{autorange:'reversed'}, margin:{l:150, r:30, t:10, b:45}});
// ---- tab 4
const abs = ['0-9','10-49','0-49','50-249','250+','50+','all'].map(s => D.ab.find(r=>r.slice===s));
P('p_ab', [{type:'scatter', mode:'markers', x:abs.map(r=>r.slice), y:abs.map(r=>r.diff_pts), marker:{size:11, color:abs.map(r=>r.significant_positive ? C.ok : C.grey)},
  error_y:{type:'data', symmetric:false, array:abs.map(r=>r.ci_high_pts - r.diff_pts), arrayminus:abs.map(r=>r.diff_pts - r.ci_low_pts), color:css('--muted')}}],
  {yaxis:{title:'diff in conversion (pts)', zeroline:true, zerolinecolor:css('--muted')}, xaxis:{title:'company size (staff)'}});
P('p_cac', [
  {type:'bar', x:D.cac.map(r=>r.country), y:D.cac.map(r=>r.cac), name:'CAC (EUR)', marker:{color:D.cac.map(r=>r.country==='ES' ? C.bad : C.a)}},
  {type:'scatter', mode:'markers', x:D.cac.map(r=>r.country), y:D.cac.map(r=>r.payback_months), name:'payback (months)', yaxis:'y2', marker:{size:11, color:C.yel, symbol:'diamond'}}],
  {margin:{l:60,r:55,t:10,b:45}, yaxis:Object.assign({title:'CAC'}, eur), yaxis2:{overlaying:'y', side:'right', title:'payback (months)', showgrid:false}});
const cc = by(D.cacm, 'country');
P('p_cacm', ['DE','ES'].filter(c=>cc[c]).map(c => ({type:'scatter', mode:'lines+markers', x:cc[c].map(r=>r.month), y:cc[c].map(r=>r.cac), name:c, line:{color: c==='ES' ? C.bad : C.a}})),
  {yaxis:Object.assign({title:'CAC (EUR)'}, eur)});
// ---- tab 5
P('p_legacy', [
  {type:'scatter', x:D.legacy.map(r=>r.month), y:D.legacy.map(r=>r.legacy_mrr), name:'legacy report (gross)', line:{color:C.bad, dash:'dot'}},
  {type:'scatter', x:D.legacy.map(r=>r.month), y:D.legacy.map(r=>r.mrr_reported), name:'reported export', line:{color:C.org}},
  {type:'scatter', x:D.legacy.map(r=>r.month), y:D.legacy.map(r=>r.mrr_net_reconciled), name:'reconciled (net)', line:{color:C.a, width:3}}],
  {yaxis:Object.assign({title:'MRR (EUR)'}, eur), shapes:shadeE3});
P('p_f1', [
  {type:'bar', x:D.fsig.map(r=>r.month), y:D.fsig.map(r=>r.new_mrr_per_wd), name:'new MRR per working day', marker:{color:D.fsig.map(r=>r.escalate ? C.bad : (r.month==='2026-02' ? C.yel : C.a))}},
  {type:'scatter', x:D.fsig.map(r=>r.month), y:D.fsig.map(r=>r.control_lower_limit), name:'control limit', line:{color:C.bad, dash:'dash'}}],
  {yaxis:Object.assign({title:'EUR per working day'}, eur), annotations:[{x:'2026-02', y:D.fsig.find(r=>r.month==='2026-02').new_mrr_per_wd, text:'Feb 2026', showarrow:true, arrowhead:2, ay:-35}]});
"""
ag = rd("activation_gap").iloc[0]
js = (js.replace("%RAW%", f"{ag.raw_gap_pts:.1f}").replace("%ADJ%", f"{ag.segment_adjusted_gap_pts:.1f}")
        .replace("%WALD%", K["ab_wald_per_activation"].split()[0]).replace("%RAWS%", K["activation_raw_gap"])
        .replace("%ADJS%", K["activation_adj_gap"]).replace("%WALDS%", K["ab_wald_per_activation"]))

build(TITLE, "Companion to the PDF case study. Real public data (Eurostat, Wikimedia pageviews, Nager.Date holidays, German VAT law, the GetMyInvoices price list) "
             "and a simulated, fictional-scale account base: the SIMULATED tag marks every view that is not GetMyInvoices data.", tabs, data, js,
      footer_extra="customers, revenue, funnels and tickets are simulated (fictional scale)")
