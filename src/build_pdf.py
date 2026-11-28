"""Build site/report/GetMyInvoices_RevOps_Case_Study.pdf: 7 pages (0 to 6), Rovio style, via pdf_kit (Edge headless).
The build fails if a card overflows or if the page count is not 7.
Run from the repository root:  python src/build_pdf.py

Title = conclusion; one PUBLIC DATA / SIMULATED / PUBLIC + SIMULATED / ILLUSTRATIVE tag on every chart card;
numbers come from data/output (headline strings via key_numbers(), copied verbatim).
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter, PercentFormatter

from common import AI, COMPANY, OUT, PUBLIC, TITLE, key_numbers
from pdf_kit import BLUE, GREEN, GREY, ORANGE, RED, VIO, card, col, grid, kpi, page, render, setup_matplotlib, svg

setup_matplotlib()
K = key_numbers()
LABEL = f"{COMPANY} · Revenue Operations Analyst (Freelance / Contract) case study"
SEG = ["0-9", "10-49", "50-249", "250+"]
SC = [BLUE, ORANGE, VIO, "#c9a227"]
EUR = FuncFormatter(lambda v, _: f"€{v / 1e6:.1f}M" if abs(v) >= 1e6 else (f"€{v / 1e3:.0f}k" if abs(v) >= 1e3 else f"€{v:.0f}"))
SIMN = "Simulated account base, fictional scale."


def N(k: str) -> str:
    """Key number, verbatim and never split across lines (check_release looks for the exact string)."""
    return f'<span style="white-space:nowrap">{K[k]}</span>'


def rd(name: str) -> pd.DataFrame:
    return pd.read_csv(OUT / f"{name}.csv")


def months_axis(ax, months, step=4):
    idx = list(range(0, len(months), step))
    ax.set_xticks(idx)
    ax.set_xticklabels([pd.Timestamp(months[i] + "-01").strftime("%b %y") for i in idx], fontsize=7)


def table(rows: list[list[str]], head: list[str]) -> str:
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><tr>{h}</tr>{b}</table>"


# ================================================================ charts
def ch_einvoice():
    e = pd.read_csv(PUBLIC / "eurostat_einvoicing.csv")
    e = e[(e.size_emp == "GE10") & (e.year == 2023)]
    geo = ["IT", "ES", "NL", "FR", "DE", "AT"]
    ein = e[e.indic_is == "E_INV4S_AP"].set_index("geo").value.reindex(geo)
    pap = e[e.indic_is == "E_INV4S_PMP"].set_index("geo").value.reindex(geo)
    fig, ax = plt.subplots(figsize=(4.4, 2.15))
    y = np.arange(len(geo))
    ax.barh(y - 0.2, ein, 0.38, color=[BLUE if g == "DE" else "#8fb0cf" for g in geo], label="send e-invoices (automatable)")
    ax.barh(y + 0.2, pap, 0.38, color=[ORANGE if g == "DE" else "#e9c9a6" for g in geo], label="send paper invoices")
    for i, (a, b) in enumerate(zip(ein, pap)):
        ax.text(a + 1, i - 0.2, f"{a:.0f}%", va="center", fontsize=6.5)
        ax.text(b + 1, i + 0.2, f"{b:.0f}%", va="center", fontsize=6.5)
    ax.set_yticks(y, geo)
    ax.invert_yaxis()
    ax.set_xlim(0, 112)
    ax.xaxis.set_major_formatter(PercentFormatter())
    ax.legend(fontsize=6.5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.16), ncol=2)
    ax.set_xlabel("enterprises with 10+ staff, 2023", fontsize=7)
    return svg(fig)


def ch_pageviews():
    p = pd.read_csv(PUBLIC / "pageviews_erechnung.csv")
    m = p.month.astype(str).str[:7].tolist()
    fig, ax = plt.subplots(figsize=(4.4, 1.75))
    ax.plot(range(len(m)), p.views, color=BLUE, lw=1.6)
    i = int(p.views.idxmax())
    ax.annotate(f"peak {int(p.views.max())} (Jan 2025)", (i, p.views.max()), xytext=(i + 3, p.views.max() * 0.9), fontsize=7,
                arrowprops={"arrowstyle": "-", "color": "#777"})
    months_axis(ax, m, 6)
    ax.set_ylabel("monthly views", fontsize=7)
    return svg(fig)


def ch_demand():
    d = rd("demand_vs_trials")
    m = d.month.tolist()
    fig, ax = plt.subplots(figsize=(6.0, 2.05))
    ax.bar(range(len(m)), d.trials_per_wd, color=[BLUE if f else "#8fb0cf" for f in d.wave_flag], label="German trials per working day (simulated)")
    ax.set_ylabel("trials / working day", fontsize=7)
    a2 = ax.twinx()
    a2.plot(range(len(m)), d.pageviews, color=ORANGE, lw=1.6, label="“E-Rechnung” pageviews (real)")
    a2.spines["right"].set_visible(True)
    a2.set_ylabel("pageviews", fontsize=7)
    months_axis(ax, m, 3)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=6.5, frameon=False, loc="upper right")
    return svg(fig)


def ch_conv(size=(6.0, 2.05)):
    q = rd("conversion_quarterly")
    fig, ax = plt.subplots(figsize=size)
    x = range(len(q))
    ax.plot(x, q.raw_conv, "o-", color=RED, lw=1.6, ms=3.5, label="raw trial-to-paid")
    ax.plot(x, q.adj_conv, "o-", color=BLUE, lw=1.6, ms=3.5, label="at the 2024 segment mix")
    a2 = ax.twinx()
    a2.plot(x, q.micro_share, ":", color="#888", lw=1.4, label="0-9 staff share of trials (right)")
    a2.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    a2.set_ylim(0, 1)
    a2.spines["right"].set_visible(True)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_xticks(list(x), [s[4:] + chr(10) + s[:4] for s in q.quarter], fontsize=6.3)
    i = q.index[q.quarter == "2025Q1"][0]
    ax.axvspan(i - 0.4, i + 0.4, color=RED, alpha=0.08)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, fontsize=6.3, frameon=False, loc="lower left", ncol=3 if size[0] > 5 else 2)
    ax.set_ylim(0.08, 0.2)
    return svg(fig)


def ch_segments():
    s = rd("conversion_segment_quarterly")
    q = rd("conversion_quarterly")
    fig, ax = plt.subplots(figsize=(6.0, 2.35))
    qs = q.quarter.tolist()
    for g, c in zip(SEG, SC):
        t = s[s.segment == g].set_index("quarter").conv.reindex(qs)
        ax.plot(range(len(qs)), t, "o-", color=c, lw=1.3, ms=3, label=f"{g} staff")
    ax.plot(range(len(qs)), q.raw_conv, "--", color="#222", lw=2, label="total")
    i = qs.index("2025Q1")
    ax.axvspan(i - 0.4, i + 0.4, color=RED, alpha=0.08)
    ax.set_xticks(range(len(qs)), [x.replace("Q", " Q") for x in qs], fontsize=6.5)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylabel("trial-to-paid", fontsize=7)
    ax.legend(fontsize=6.5, frameon=False, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.13))
    return svg(fig)


def ch_recon(size=(6.2, 2.45)):
    r = rd("mrr_reconciliation")
    m = r.month.tolist()
    fig, ax = plt.subplots(figsize=size)
    x = range(len(m))
    ax.plot(x, r.mrr_reported, color=RED, lw=1.8, label="reported (billing export)")
    ax.plot(x, r.mrr_subs_fixed, color=BLUE, lw=2.2, label="reconciled (annual price / 12)")
    ax.plot(x, r.mrr_invoices, ":", color=GREEN, lw=1.6, label="rebuilt from invoices")
    i = m.index("2025-09")
    ax.axvspan(i - 0.5, len(m) - 0.5, color=RED, alpha=0.07)
    ax.text(i, ax.get_ylim()[1] * 0.97, " new billing tool (2025-09-01)", fontsize=6.5, color=RED, va="top")
    ax.yaxis.set_major_formatter(EUR)
    months_axis(ax, m, 4)
    ax.legend(fontsize=6.5, frameon=False, loc="upper left", bbox_to_anchor=(0, 0.9))
    return svg(fig)


def ch_gap():
    r = rd("mrr_reconciliation")
    m = r.month.tolist()
    fig, ax = plt.subplots(figsize=(4.6, 1.95))
    ax.bar(range(len(m)), r.gap_reported_vs_invoices, color=[RED if f else GREY for f in r.flag])
    ax.axhline(0.02, color=RED, ls="--", lw=1)
    ax.text(1, 0.03, "alert threshold 2%", fontsize=6.5, color=RED)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylabel("reported vs invoices", fontsize=7)
    months_axis(ax, m, 6)
    return svg(fig)


def ch_bridge():
    b = rd("mrr_bridge")
    m = b.month.tolist()
    x = np.arange(len(m))
    fig, ax = plt.subplots(figsize=(4.6, 2.1))
    ax.bar(x, b.new_mrr, color=BLUE, label="new")
    ax.bar(x, b.expansion_mrr, bottom=b.new_mrr, color=GREEN, label="expansion")
    ax.bar(x, -b.contraction_mrr.abs(), color="#c9a227", label="contraction")
    ax.bar(x, -b.churned_mrr.abs(), bottom=-b.contraction_mrr.abs(), color=RED, label="churn")
    ax.axhline(0, color="#999", lw=0.6)
    ax.yaxis.set_major_formatter(EUR)
    months_axis(ax, m, 6)
    ax.legend(fontsize=6.3, frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.16))
    return svg(fig)


def ch_activation():
    a = rd("activation_gap").iloc[0]
    vals = [a.raw_gap_pts, a.segment_adjusted_gap_pts, float(K["ab_wald_per_activation"].split()[0])]
    labs = ["raw gap\n(activated vs not)", "same company size\n(within segments)", "randomised A/B\n(Wald, per activation)"]
    fig, ax = plt.subplots(figsize=(4.6, 1.95))
    ax.bar(labs, vals, color=[GREY, BLUE, GREEN], width=0.55)
    for i, v in enumerate(vals):
        ax.text(i, v + 0.5, f"{v:.1f} pts", ha="center", fontsize=7.5, fontweight="bold")
    ax.set_ylim(0, 25)
    ax.tick_params(axis="x", labelsize=6.8)
    ax.set_ylabel("conversion gap (pts)", fontsize=7)
    return svg(fig)


def ch_ab():
    e = rd("experiment_readout").set_index("slice")
    order = ["0-9", "10-49", "0-49", "50-249", "250+", "50+"]
    e = e.loc[order]
    fig, ax = plt.subplots(figsize=(4.6, 1.95))
    x = np.arange(len(order))
    col_ = [GREEN if s else GREY for s in e.significant_positive]
    ax.errorbar(x, e.diff_pts, yerr=[e.diff_pts - e.ci_low_pts, e.ci_high_pts - e.diff_pts], fmt="none", ecolor="#888", capsize=3, lw=1)
    ax.scatter(x, e.diff_pts, color=col_, s=28, zorder=3)
    for i, v in enumerate(e.diff_pts):
        ax.text(i + 0.12, v, f"{v:+.1f}", fontsize=6.5, va="center")
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_xticks(x, [f"{s}\n(n={int(r.n_control + r.n_treatment):,})" for s, r in e.iterrows()], fontsize=6.3)
    ax.set_ylabel("treated - control (pts)", fontsize=7)
    return svg(fig)


def ch_incident():
    d = rd("incident_impact").set_index("exposed")
    fig, axs = plt.subplots(1, 3, figsize=(4.6, 1.75))
    pairs = [("invoices / account-week\nduring outage", "inv_per_week_during", 1), ("tickets / 100 accounts\nper week", "tickets_per_100_accounts_week_during", 1),
             ("60-day churn", "churn_60d", 100)]
    for ax, (t, c, mult) in zip(axs, pairs):
        v = [d.loc[True, c] * mult, d.loc[False, c] * mult]
        ax.bar(["P017", "others"], v, color=[RED, GREY], width=0.6)
        for i, y in enumerate(v):
            ax.text(i, y, f"{y:.1f}" + ("%" if mult == 100 else ""), ha="center", va="bottom", fontsize=6.5)
        ax.set_title(t, fontsize=6.8)
        ax.tick_params(labelsize=6.5)
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
        ax.set_ylim(0, max(v) * 1.25)
    fig.tight_layout(w_pad=0.6)
    return svg(fig)


def ch_auc():
    a = rd("model_auc")
    fig, ax = plt.subplots(figsize=(4.6, 1.45))
    labs = ["with leaked ticket field", "ticket field dated correctly", "usage, plan, segment only"]
    ax.barh(labs, a.auc_test, color=[RED, BLUE, GREY], height=0.55)
    for i, v in enumerate(a.auc_test):
        ax.text(v + 0.005, i, f"{v:.2f}", va="center", fontsize=7)
    ax.set_xlim(0.5, 1.02)
    ax.invert_yaxis()
    ax.tick_params(axis="y", labelsize=6.8)
    ax.set_xlabel("test AUC (churn within 90 days)", fontsize=7)
    return svg(fig)


def ch_matrix():
    fig, ax = plt.subplots(figsize=(5.2, 2.15))
    pts = [("A1 guided setup 0-49", 1.0, 3.0, K["a1_mrr_central"] + " MRR", GREEN),
           ("A2 billing export fix", 1.5, 2.95, K["mrr_overstatement_eur"] + " misreported", BLUE),
           ("A3 connector alerting", 2.0, 2.0, K["a3_mrr_central"] + " MRR / incident", ORANGE)]
    for name, x, y, val, c in pts:
        ax.scatter(x, y, s=260 if "A2" in name else (220 if "A1" in name else 120), color=c, alpha=0.85, zorder=3)
        if "A1" in name:
            ax.text(x, y + 0.14, f"{name}\n{val}", fontsize=6.8, va="bottom", ha="center")
        elif "A2" in name:
            ax.text(x + 0.05, y - 0.14, f"{name}\n{val}", fontsize=6.8, va="top", ha="left")
        else:
            ax.text(x + 0.09, y, f"{name}\n{val}", fontsize=6.8, va="center")
    ax.set_xlim(0.7, 2.9)
    ax.set_ylim(1.5, 3.5)
    ax.set_xticks([1, 1.5, 2], ["low", "low-medium", "medium"], fontsize=6.8)
    ax.set_yticks([2, 3], ["medium", "high"], fontsize=6.8)
    ax.set_xlabel("effort", fontsize=7)
    ax.set_ylabel("data confidence", fontsize=7)
    ax.axvspan(0.7, 1.75, ymin=0.5, color=GREEN, alpha=0.06)
    ax.text(0.75, 2.55, "do now", fontsize=6.5, color=GREEN)
    return svg(fig)


def ch_cac():
    c = rd("cac_launch")
    c = c[c.country != "IT"]
    fig, ax = plt.subplots(figsize=(4.4, 1.9))
    x = np.arange(len(c))
    ax.bar(x, c.cac, color=[RED if g == "ES" else BLUE for g in c.country], width=0.55)
    for i, (v, p) in enumerate(zip(c.cac, c.payback_months)):
        ax.text(i, v + 60, f"€{v:,.0f}\n{p:.1f} mo", ha="center", fontsize=6.5)
    ax.set_xticks(x, c.country)
    ax.yaxis.set_major_formatter(EUR)
    ax.set_ylim(0, c.cac.max() * 1.35)
    ax.set_ylabel("CAC (launch window)", fontsize=7)
    return svg(fig)


def ch_f1():
    f = rd("false_signal")
    m = f.month.tolist()
    fig, ax = plt.subplots(figsize=(4.4, 1.9))
    cols = [RED if e else (ORANGE if mo == "2026-02" else "#8fb0cf") for mo, e in zip(m, f.escalate)]
    ax.bar(range(len(m)), f.new_mrr_per_wd, color=cols)
    ax.plot(range(len(m)), f.control_lower_limit, "--", color=RED, lw=1, label="control limit (6-month mean - 2 SD)")
    i = m.index("2026-02")
    ax.annotate("Feb 2026", (i, f.new_mrr_per_wd[i]), xytext=(i - 9, f.new_mrr_per_wd.max() * 0.95), fontsize=6.5,
                arrowprops={"arrowstyle": "-", "color": "#777"})
    j = m.index("2025-02")
    ax.annotate("Feb 2025: escalated", (j, f.new_mrr_per_wd[j]), xytext=(j - 9, f.new_mrr_per_wd.max() * 1.12), fontsize=6.5,
                arrowprops={"arrowstyle": "-", "color": "#777"})
    ax.yaxis.set_major_formatter(EUR)
    ax.set_ylabel("new MRR / working day", fontsize=7)
    ax.set_ylim(0, f.new_mrr_per_wd.max() * 1.25)
    months_axis(ax, m, 6)
    ax.legend(fontsize=6.3, frameon=False, loc="lower right")
    return svg(fig)


# ================================================================ pages
ai_claims = 7
OVMETHOD = card("Method in three lines",
                "<p>1. <b>Reconcile and define</b>: DuckDB staging of five exports, 11 data-quality checks, one metric layer (15 metrics) and an audit of the old report.</p>"
                "<p>2. <b>Explain, not describe</b>: mix-adjusted conversion, size-adjusted activation, a randomised A/B, exposed vs unexposed accounts, working-day control charts.</p>"
                f"<p>3. <b>Prove it</b>: 8 planted events and 1 false signal, all recovered by rules and SQL tests (36 pass), compared with the hidden truth by script; "
                f"{ai_claims} AI-style claims checked against data and the law.</p>")

pages = []
# ---------------------------------------------------------------- page 0
pages.append(page(0, f"Overview · {LABEL}",
    f"Trial-to-paid did not fall at constant mix ({N('conv_adj_yoy_q1_2025')}); reported MRR is {N('mrr_overstatement_oct_2026')} too high, "
    f"and setup plus connector fixes put {N('mrr_at_stake')} MRR at stake",
    "Real: Eurostat, Wikimedia pageviews, German VAT law (UStG), public holidays, the GetMyInvoices price list. "
    "Simulated: a fictional-scale account base priced on that list (marketing, CRM, product, billing, support) and an old KPI report to audit.",
    '<div class="kpis">'
    + kpi(K["conv_adj_yoy_q1_2025"], f"trial-to-paid, Q1 2025 vs Q1 2024, at the 2024 segment mix (raw: {N('conv_raw_yoy_q1_2025')})", "sim")
    + kpi(K["mrr_overstatement_oct_2026"], f"reported MRR above reconciled MRR in Oct 2026 ({N('mrr_overstatement_eur')} a month)", "sim")
    + kpi(K["ab_effect_0_49"], f"trial-to-paid from the guided portal-setup e-mail, 0-49 staff, 95% CI {N('ab_ci_0_49')}", "sim")
    + kpi(K["payback_es"], f"CAC payback in Spain vs {N('payback_de')} in Germany (CAC {N('cac_ratio_es_de')})", "sim")
    + "</div>"
    + grid("1fr 1.55fr",
           col(card("Five questions", "<ol>"
                "<li>Did the e-invoicing deadline really drive trials, and which customers came?</li>"
                f"<li>Did trial-to-paid really fall in Q1 2025 ({N('conv_raw_q1_2024')} → {N('conv_raw_q1_2025')}), or did the mix change?</li>"
                "<li>Which numbers in the current reports are wrong, by how much, and why?</li>"
                "<li>What actually causes conversion and churn, as opposed to what only correlates with it?</li>"
                "<li>Which three actions come first, with what impact, effort, data confidence and success metric?</li></ol>"),
           card("Raw vs constant-mix trial-to-paid, by quarter", ch_conv((4.6, 2.45)), "sim", style="flex:1")),
           col(card("Three recommendations", "<ol>"
                f"<li><b>Send the guided portal-setup e-mail to every 0-49 staff trial</b> (A/B {N('ab_effect_0_49')}); worth {N('a1_mrr_central')} MRR after 12 cohorts "
                f"(range {N('a1_mrr_range')}). Success: holdout gap above +1.5 pts after 8 weeks. Not for 50+ staff ({N('ab_effect_50_plus')}).</li>"
                f"<li><b>Fix the billing export</b> (annual price / 12, duplicate guard) and run <i>dq_monitor</i> monthly: {N('mrr_overstatement_eur')} of MRR is misreported. "
                "Success: subscription vs invoice gap below 0.5% with 0 duplicates.</li>"
                f"<li><b>Alert on connector ticket spikes</b> (≥ 4x the 8-week median): the P017 outage cost {N('p017_excess_churn_mrr')} MRR in excess churn; "
                f"alerting is assumed to save {N('a3_mrr_central')} MRR per incident. Success: alert within 1 business day.</li></ol>"
                f"<p style='margin-top:2mm'>Not recommended: an alert on the February 2026 dip in new MRR ({N('f1_raw_mom')} raw, {N('f1_per_wd_mom')} per working day). "
                "Spain stays on a watch list (channel test), not a fourth action.</p>"),
           grid("0.8fr 1.2fr", OVMETHOD, card("Reported vs reconciled MRR", ch_recon((4.6, 2.5)), "sim")))), LABEL))

# ---------------------------------------------------------------- page 1
missions = [
    ("M1 customer journey · M4 study changes", "Funnel, MRR bridge, cohorts (p. 2-3; dashboard tabs 1-3)"),
    ("M2 consistent metrics · M16 documentation", "One metric layer, 15-metric dictionary, assumptions (p. 3; tab 5)"),
    ("M3 extract, combine, clean, validate", "Staging + 11 data-quality checks, billing reconciliation (p. 3)"),
    ("M5 causes · M7 hypotheses · M8 evidence vs correlation", "Mix adjustment, size control, hypothesis log (p. 2, 4)"),
    ("M6 review existing reports", "Old KPI report audit: 3 defects quantified (p. 3)"),
    ("M9 impact · M10 priorities incl. data confidence", "Impact ranges, effort, confidence, success metrics (p. 5)"),
    ("M11 present for decisions", "This report, decision memo (p. 0, 5)"),
    ("M12 dashboards, models, automation", "5-tab dashboard; dq_monitor exits 1 on the raw export (tab 5)"),
    ("M13 evaluate implemented changes", "A/B readout with CI and sample-ratio check (p. 4)"),
    ("M14 use AI tools · M15 validate AI outputs", f"{ai_claims} AI-style claims checked against data and law (p. 6)"),
]
prices = [["Essential", "€19"], ["Small", "€39"], ["Standard", "€59"], ["Professional", "€99"], ["Advanced", "€179"], ["Business", "€499"]]
pages.append(page(1, f"1 · {COMPANY}, the e-invoicing wave and the job",
    f"{N('de_paper_2023')} of German firms with 10+ staff still sent paper invoices in 2023, and the general paper window closes on 31 Dec 2026",
    f"Public facts read on 28 Nov 2026; company figures are company claims. Germany: {N('de_einvoice_2018')} (2018) → {N('de_einvoice_2023')} (2023) of firms sent automatable e-invoices; "
    f"Italy, under a mandate: {N('it_einvoice_2023')}.",
    grid("0.95fr 1.05fr 1.15fr",
         col(card(f"{COMPANY} in published facts",
                  "<ul><li>A product of <b>fino data services GmbH</b>, Kassel (Amtsgericht Kassel HRB 17436; VAT id valid on the EU VIES service).</li>"
                  "<li>Company claims (getmyinvoices.com/en): “over 20,000 customers”; invoices collected “from over 10,000 online portals”, e-mail inboxes and a mobile app.</li>"
                  f"<li>The public portal sitemap lists {N('portal_pages')} English portal pages (29 sitemaps): pages, not active connectors.</li>"
                  "<li>Site in 6 languages; 11 open roles on the official job board, including Spain (Oct 2026) and Italy (Nov 2026) market roles.</li>"
                  f"<li>{N('de_enterprises_2024')} enterprises in Germany in 2024 (Eurostat), most with 0-9 staff.</li></ul>", "pub"),
             card("Monthly price list (excl. VAT), as stated by GetMyInvoices",
                  table(prices[:3], ["Plan", "Month"]).replace("</table>", "")
                  + "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in prices[3:]) + "</table>",
                  "pub", "getmyinvoices.com/en/prices, read 28 Nov 2026; -5% on annual billing; setup €79 / 30 min. The simulation uses this grid.")),
         col(card("Germany lags on e-invoices and still sends paper", ch_einvoice(), "pub", "Eurostat isoc_eb_ics, 2023, share of enterprises with 10+ staff."),
             card(f"Interest in “E-Rechnung” peaked at {N('pageviews_peak')} views in Jan 2025", ch_pageviews(), "pub",
                  "de.wikipedia pageviews (Wikimedia REST API), Jan 2022 to Oct 2026: an interest index, not sales. "
                  "UStG §27 Abs. 38: paper allowed until 31 Dec 2026 for 2025-2026 sales; until 31 Dec 2027 if prior-year turnover ≤ €800,000.")),
         card("What the job asks (M1-M16), and where this study answers it",
              table([[a, b] for a, b in missions], ["Missions of the posting", "In this study"]), "",
              "Posting: Revenue Operations Analyst (Freelance / Contract), 100% remote, published on the company's job board on 15 Jul 2026.")), LABEL))

# ---------------------------------------------------------------- page 2
s = rd("conversion_segment_quarterly")
s = s[s.quarter.isin(["2024Q1", "2025Q1"])].pivot(index="segment", columns="quarter", values=["conv", "share", "trials"]).reindex(SEG)
s25 = rd("conversion_segment_quarterly").query("quarter == '2025Q1'").set_index("segment").reindex(SEG)
seg_rows = [[g, f"{s.loc[g, ('share', '2024Q1')]:.0%} → {s.loc[g, ('share', '2025Q1')]:.0%}",
             f"{s.loc[g, ('conv', '2024Q1')]:.1%} → {s.loc[g, ('conv', '2025Q1')]:.1%}",
             f"{s25.loc[g, 'yoy_pts']:+.1f} (± {s25.loc[g, 'yoy_se_pts']:.1f})", f"{int(s25.loc[g, 'trials']):,}"] for g in SEG]
q = rd("conversion_quarterly").set_index("quarter")
seg_rows.append(["<b>Total</b>", "100%", f"<b>{K['conv_raw_q1_2024']} → {K['conv_raw_q1_2025']}</b>", f"<b>{K['conv_raw_yoy_q1_2025']}</b> (at 2024 mix {K['conv_adj_yoy_q1_2025']})",
                 f"{int(q.loc['2025Q1', 'trials']):,}"])
pages.append(page(2, "2 · Funnel and conversion (M1, M4, M5)",
    f"Conversion did not fall, the trial mix did: {N('conv_adj_yoy_q1_2025')} at constant mix vs {N('conv_raw_yoy_q1_2025')} raw in Q1 2025",
    f"The deadline wave brought mostly micro firms ({N('micro_share_q1_2024')} → {N('micro_share_q1_2025')} of trials), which convert less; "
    "no size segment got meaningfully worse, so “lower lead quality” is not the cause.",
    grid("1fr 1fr",
         col(card(f"German trials per working day reached {N('wave_peak_ratio')} the H1-2024 baseline (Sep 2024 - Jan 2025)", ch_demand(), "mix",
                  "Bars: simulated trials (dark = months ≥ 3x baseline, flagged by sql/04). Line: real pageviews; micro-firm organic trials track them (correlation 0.96)."),
             card("Raw conversion fell in Q1 2025; at the 2024 segment mix it stayed flat", ch_conv(), "sim",
                  "Mix-adjusted = each segment's conversion weighted by the 2024 mix (direct standardisation, sql/05). Only Q1 2025 is flagged.")),
         col(card("Total and each segment in one chart: the total fell, the segments did not", ch_segments(), "sim", SIMN),
             card("Q1 2025 vs Q1 2024 by company size", table(seg_rows, ["Staff", "Share of trials", "Trial-to-paid", "YoY pts (± s.e.)", "Trials Q1 25"]), "sim",
                  "0-9, 10-49 and 50-249 are flat or up. 250+ is -4.5 pts on 298 trials (standard error 4.3 pts): within noise, so not read as a decline.")),
    ), LABEL))

# ---------------------------------------------------------------- page 3
ld = rd("legacy_defects").set_index("defect")
legacy_rows = [
    ["D1 two meanings of “conversion”", f"marketing: paid / visits {ld.loc['D1', 'legacy_value_a']:.2%}; sales: paid / trials {ld.loc['D1', 'legacy_value_b']:.2%}",
     f"one definition, by trial cohort: {ld.loc['D1', 'correct_value']:.2%}"],
    ["D2 MRR gross of VAT, raw export", f"€{ld.loc['D2', 'legacy_value_a']:,.0f} in Oct 2026, {N('legacy_mrr_overstatement_oct_2026')} too high", f"net, reconciled: {N('mrr_reconciled_oct_2026')}"],
    ["D3 “MRR churn” counted accounts", f"logo churn {N('logo_churn_avg')} a month (average)", f"revenue churn {N('revenue_churn_avg')}; report both"],
]
pages.append(page(3, "3 · Revenue and metric reliability (M2, M3, M6, M16)",
    f"Reported MRR is overstated by {N('mrr_overstatement_oct_2026')} in Oct 2026: since Sep 2025, new annual plans are booked as monthly",
    f"The new billing tool exports annual plans at the annual amount and duplicated {N('dup_invoices')} invoice ids. "
    f"Reconciled to invoices, MRR is {N('mrr_reconciled_oct_2026')}, not {N('mrr_reported_oct_2026')}.",
    grid("1.3fr 1fr",
         col(card(f"Reported vs reconciled MRR: {N('mrr_overstatement_eur')} a month too high by Oct 2026", ch_recon(), "sim",
                  "The gap grows every month because each new annual plan adds 12x its MRR; renewals of older rows are unaffected. " + SIMN),
             card("The old KPI report: three defects, quantified and fixed", table(legacy_rows, ["Defect", "Old report", "Correction"]), "sim",
                  "Full audit in docs/legacy_report_review.md; definitions in docs/metric_dictionary.md.")),
         col(card("The reconciliation rule flags every month since Sep 2025, none before", ch_gap(), "sim",
                  "sql/07: subscription MRR vs MRR rebuilt from invoices, alert above 2%. After the fix the gap is 0 in every month."),
             card(f"MRR bridge (reconciled): 12-month NRR {N('nrr_oct_2026')}, GRR {N('grr_oct_2026')} in Oct 2026", ch_bridge(), "sim",
                  "New, expansion, contraction and churned MRR per month, net of VAT; the bridge closes to the cent."))), LABEL))

# ---------------------------------------------------------------- page 4
pages.append(page(4, "4 · Causes, not correlations (M5, M7, M8, M13)",
    f"Early portal setup is causal, but worth about {N('ab_wald_per_activation')} per activated trial, not the raw {N('activation_raw_gap')} gap",
    "Activation (≥ 3 portals in 7 days) is partly a size effect; the randomised e-mail isolates the causal part. Two other “drivers” were artefacts or incidents.",
    grid("1fr 1fr",
         col(card(f"Same size, the activation gap shrinks to {N('activation_adj_gap')}; the A/B gives {N('ab_wald_per_activation')}", ch_activation(), "sim",
                  "Raw: activated vs not. Same size: gap within each size segment, weighted by segment (a logistic model with segment gives 13.7 pts). A/B: conversion gain / activation gain from the randomised e-mail."),
             card(f"Portal P017 outage (9 Feb - 2 Mar 2026): invoices {N('p017_invoice_drop')}, tickets {N('p017_ticket_ratio')}, 60-day churn {N('p017_churn_ratio')}",
                  ch_incident(), "sim",
                  f"Found by the weekly rule (tickets ≥ 4x the 8-week median), its only alert. 1,876 exposed accounts; excess churn {N('p017_excess_churn_mrr')} MRR.")),
         col(card(f"Guided setup e-mail: {N('ab_effect_0_49')} {N('ab_ci_0_49')} for 0-49 staff, {N('ab_effect_50_plus')} for 50+", ch_ab(), "sim",
                  "Trial-to-paid, treated - control, 95% CI; 2 Mar - 31 May 2026, 50/50 split, sample-ratio check passed (chi² 0.12). Green = CI above 0."),
             card(f"Churn model: AUC {N('auc_with_leak')} with a leaked field, {N('auc_without_leak')} without", ch_auc(), "sim",
                  "The “cancellation” ticket is logged 0-5 days after churn: 97% of flags are dated after the prediction date. Dated correctly it adds nothing."))), LABEL))

# ---------------------------------------------------------------- page 5
imp = rd("impact_estimates")
act_rows = [
    [f"<b>A1</b> guided setup e-mail, 0-49 staff", f"{N('a1_mrr_central')} MRR after 12 cohorts ({N('a1_mrr_range')})", "low", "high (randomised)", "holdout gap > +1.5 pts after 8 weeks"],
    [f"<b>A2</b> billing export fix + monthly dq_monitor", f"{N('mrr_overstatement_eur')} MRR misreported (not revenue)", "low-medium", "high (reconciled)", "gap < 0.5%, 0 duplicates, exit code 0"],
    [f"<b>A3</b> connector alerting", f"{N('a3_mrr_central')} MRR per incident (€{imp.low[2]:,.0f}-€{imp.high[2]:,.0f})", "medium", "medium (one incident)", "alert < 1 business day; churn ratio < 1.3x"],
]
pages.append(page(5, "5 · Impact and priorities (M9, M10, M11)",
    f"Fix first: guided setup for 0-49 staff, the billing export, connector alerting ({N('mrr_at_stake')} MRR at stake)",
    "MRR at stake = A1 + A3 central estimates; A2 is a reporting error, so it is ranked first for trust but not counted as revenue. "
    "Spain and the February dip are explicitly not actions.",
    grid("1.12fr 1fr",
         col(card("Three actions: impact, effort, data confidence, success metric", table(act_rows, ["Action", "Impact (central, range)", "Effort", "Confidence", "Keep if"]), "sim",
                  "Ranges and assumptions in docs/impact_and_prioritisation.md; one-page decision memo in docs/decision_memo.md."),
             card("Impact × effort × data confidence", ch_matrix(), "sim", "Effort and confidence are documented judgements; impact values from the simulated data.")),
         col(card(f"Spain: CAC {N('cac_es')}, {N('cac_ratio_es_de')} Germany ({N('cac_de')}); payback {N('payback_es')} vs {N('payback_de')}", ch_cac(), "sim",
                  "Launch windows (ES from Apr 2026). Payback = CAC / (new-account ARPA × 80% gross margin, an assumption). Italy (5 accounts) is too young to read."),
             card(f"Feb 2026 new MRR: {N('f1_raw_mom')} raw, {N('f1_per_wd_mom')} per working day: not escalated", ch_f1(), "sim",
                  f"20 German working days vs 21 in January (Nager.Date holidays). The raw -3% rule fired {N('f1_raw_alerts')} times in 33 months; "
                  f"the per-working-day control chart escalated {N('f1_escalations')} (Feb 2025, end of the demand wave)."))), LABEL))

# ---------------------------------------------------------------- page 6
src_rows = [
    ["Eurostat isoc_eb_ics (e-invoicing) and sbs_sc_ovw (enterprises)", "market context, segment weights · Eurostat reuse policy (CC BY 4.0)"],
    ["Wikimedia REST API, de.wikipedia pageviews “E-Rechnung”", "demand index calibrating simulated trials · CC0 data"],
    ["Nager.Date public holidays 2024-2026 (6 countries)", "working days (F1) · free public API (open source, MIT)"],
    ["gesetze-im-internet.de: UStG §14, §27 Abs. 38", "legal deadlines quoted as written · official German federal law"],
    ["getmyinvoices.com: home page, prices, portal sitemap; company job board", "company claims, price grid, open roles · read only, cited"],
    ["Simulated exports (seed 42): marketing, CRM, product, billing, support, old KPI report", "all business figures · SIMULATED, fictional scale"],
]
tc = rd("truth_comparison")
truth_rows = [[r.event_id, r.description.split(":")[0], str(r.found_by_analysis).replace("['2025Q1']", "2025Q1")] for r in tc.itertuples()]
pages.append(page(6, "6 · Methods, limits and AI note",
    "Every number is reproducible from public sources or from a seeded simulation, and every simulated item is labelled as such",
    "Sources read on 28 Nov 2026. Repository: SQL (DuckDB), Python, one notebook, business documents, automated data-quality monitor, dashboard.",
    grid("1.12fr 0.8fr 1.1fr",
         col(card("Sources and licences", table(src_rows, ["Source", "Use · terms"]), "pub",
                  "GetMyInvoices figures are quoted as company claims, with the page and date; no internal data was used."),
             card("Limits", "<ul>"
                  "<li>Customers, revenue, funnels, tickets and the A/B test are simulated at a fictional scale: they show the method, not GetMyInvoices' results.</li>"
                  "<li>Pageviews measure interest, not purchases; Eurostat covers firms with 10+ staff and three survey years.</li>"
                  "<li>Gross margin (80%), alerting effect (25-75%) and segment propensities are assumptions (docs/assumptions.md).</li>"
                  "<li>Legal dates are quoted from the law text, not interpreted: this is not tax or legal advice.</li></ul>")),
         col(card("Method", "<ul>"
              "<li>DuckDB SQL 01-13: staging (country codes, duplicates), 11 quality checks, metric layer, funnel, mix adjustment, MRR bridge, reconciliation, cohorts, drivers, incident, A/B, CAC, working days.</li>"
              "<li>36 SQL tests, one per planted event (E1-E8) plus F1 proving the false signal is not escalated.</li>"
              f"<li>{ai_claims} AI-style claims checked against the data and the official law text: 5 wrong, 1 partly correct, 1 unverifiable as stated (docs/ai_validation_log.md).</li>"
              "<li>Churn model: logistic regression, trained on 2025 snapshots, tested on 2026; feature dates checked against the prediction date.</li></ul>"
              "<h2 style='margin-top:3mm'>How to re-run (repository root)</h2>"
              "<ol style='font-family: Consolas, monospace; font-size: 7.4pt;'><li>pip install -r requirements.txt</li><li>python run_all.py</li></ol>"),
             card("AI note", f"<p>{AI}</p>")),
         card("Planted events vs what the analysis found (9 of 9 match)", table(truth_rows, ["Id", "Planted (hidden truth)", "Found by the rules"]), "sim",
              "src/compare_truth.py compares SQL outputs with data/_hidden_truth.csv (kept local); data/output/truth_comparison.csv is published.")), LABEL))

render(pages, TITLE)
