"""Collect the public data (cached in data/raw/http/, derived tables in data/public/).
Sources: Eurostat (isoc_eb_ics, sbs_sc_ovw), gesetze-im-internet.de (UStG §14, §27), Wikimedia Pageviews,
Nager.Date public holidays, GetMyInvoices portal sitemap (published pages only, 1 request / 2 s).
Run:  python src/collect_public.py
"""
from __future__ import annotations

import calendar
import html
import json
import re
import sys
from datetime import date

import pandas as pd

from common import PUBLIC, polite_get

sys.stdout.reconfigure(encoding="utf-8")
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
COUNTRIES = ["DE", "AT", "ES", "IT", "FR", "NL"]


def jsonstat_to_df(js: dict) -> pd.DataFrame:
    """Flatten a Eurostat JSON-stat 2.0 response into a long table."""
    ids, sizes = js["id"], js["size"]
    cats = []
    for d in ids:
        idx = js["dimension"][d]["category"]["index"]
        order = sorted(idx, key=idx.get) if isinstance(idx, dict) else idx
        cats.append(order)
    rows = []
    for k, v in js["value"].items():
        k = int(k)
        coord = []
        for s in reversed(sizes):
            coord.append(k % s)
            k //= s
        coord = list(reversed(coord))
        rows.append({d: cats[i][coord[i]] for i, d in enumerate(ids)} | {"value": v})
    return pd.DataFrame(rows)


def eurostat() -> None:
    q1 = ("isoc_eb_ics?" + "&".join(f"geo={g}" for g in COUNTRIES)
          + "&indic_is=E_INV4S_AP&indic_is=E_INV4R_AP&indic_is=E_INV4S_PMP&size_emp=GE10&size_emp=10-49"
          + "&unit=PC_ENT&lang=EN")
    df = jsonstat_to_df(json.loads(polite_get(EUROSTAT + q1)))
    df = df.rename(columns={"time": "year"})[["geo", "indic_is", "size_emp", "year", "value"]]
    df.sort_values(["indic_is", "size_emp", "geo", "year"]).to_csv(PUBLIC / "eurostat_einvoicing.csv", index=False)
    q2 = ("sbs_sc_ovw?" + "&".join(f"geo={g}" for g in COUNTRIES)
          + "&indic_sbs=ENT_NR&nace_r2=B-S_X_O_S94&lang=EN")
    df2 = jsonstat_to_df(json.loads(polite_get(EUROSTAT + q2)))
    df2 = df2.rename(columns={"time": "year"})
    keep = [c for c in ["geo", "size_emp", "year", "value"] if c in df2.columns]
    df2[keep].sort_values(keep[:-1]).to_csv(PUBLIC / "eurostat_enterprises.csv", index=False)
    print("eurostat:", len(df), "+", len(df2), "rows")


def ustg() -> None:
    base = "https://www.gesetze-im-internet.de/ustg_1980/"
    t14 = polite_get(base + "__14.html").decode("iso-8859-1")
    t27 = polite_get(base + "__27.html").decode("iso-8859-1")
    txt27 = re.sub(r"<[^>]+>", " ", t27)
    txt27 = re.sub(r"\s+", " ", html.unescape(txt27).replace("\xa0", " "))
    m = re.search(r"\(38\)(.{0,1800})", txt27)
    abs38 = m.group(1) if m else ""
    facts = [
        {"fact": "s14_defines_elektronische_rechnung", "found": "elektronische Rechnung" in t14,
         "source": base + "__14.html"},
        {"fact": "s27_abs38_present", "found": bool(m), "source": base + "__27.html"},
        {"fact": "s27_abs38_mentions_31_dec_2026", "found": "31. Dezember 2026" in abs38,
         "source": base + "__27.html"},
        {"fact": "s27_abs38_mentions_31_dec_2027", "found": "31. Dezember 2027" in abs38,
         "source": base + "__27.html"},
        {"fact": "s27_abs38_mentions_turnover_800000", "found": "800 000" in abs38 or "800.000" in abs38,
         "source": base + "__27.html"},
    ]
    pd.DataFrame(facts).assign(checked=str(date.today())).to_csv(PUBLIC / "ustg_facts.csv", index=False)
    print("ustg:", sum(f["found"] for f in facts), "/", len(facts), "facts found")


def pageviews() -> None:
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/de.wikipedia/all-access/user/"
           "E-Rechnung/monthly/20220101/20261031")
    items = json.loads(polite_get(url))["items"]
    df = pd.DataFrame([{"month": f"{i['timestamp'][:4]}-{i['timestamp'][4:6]}", "views": i["views"]} for i in items])
    df.to_csv(PUBLIC / "pageviews_erechnung.csv", index=False)
    print("pageviews:", len(df), "months, max", df.views.max(), "in", df.loc[df.views.idxmax(), "month"])


def holidays() -> None:
    rows = []
    for y in (2024, 2025, 2026):
        for c in COUNTRIES:
            for h in json.loads(polite_get(f"https://date.nager.at/api/v3/PublicHolidays/{y}/{c}", delay=0.5)):
                # national holidays only (global = true) so that every country uses the same rule
                if h.get("global", True):
                    rows.append({"country": c, "date": h["date"], "name": h["name"]})
    hol = pd.DataFrame(rows).drop_duplicates(["country", "date"])
    hol.to_csv(PUBLIC / "public_holidays.csv", index=False)
    hs = set(zip(hol.country, hol.date))
    wd = []
    for y in (2024, 2025, 2026):
        for mth in range(1, 13):
            n = calendar.monthrange(y, mth)[1]
            for c in COUNTRIES:
                k = sum(1 for d in range(1, n + 1)
                        if date(y, mth, d).weekday() < 5 and (c, f"{y}-{mth:02d}-{d:02d}") not in hs)
                wd.append({"country": c, "month": f"{y}-{mth:02d}", "working_days": k, "calendar_days": n})
    pd.DataFrame(wd).to_csv(PUBLIC / "working_days.csv", index=False)
    print("holidays:", len(hol), "national holidays; working-day table", len(wd), "rows")


def portals() -> None:
    try:
        idx = polite_get("https://www.getmyinvoices.com/portals-assets/sitemaps/sitemap.xml", delay=2).decode()
        subs = re.findall(r"<loc>([^<]+)</loc>", idx)
        en = [u for u in subs if "sitemap-en-portals-" in u]
        n = 0
        for u in en:
            n += len(re.findall(r"<loc>", polite_get(u, delay=2).decode()))
        out = {"sub_sitemaps": len(subs), "en_portal_sitemaps": len(en), "en_portal_pages": n, "status": "ok"}
    except Exception as exc:  # fallback: cite the company claim only
        out = {"sub_sitemaps": None, "en_portal_sitemaps": None, "en_portal_pages": None, "status": str(exc)[:120]}
    pd.DataFrame([out | {"checked": str(date.today())}]).to_csv(PUBLIC / "portal_sitemap_count.csv", index=False)
    print("portals:", out)


if __name__ == "__main__":
    PUBLIC.mkdir(parents=True, exist_ok=True)
    eurostat()
    ustg()
    pageviews()
    holidays()
    portals()
