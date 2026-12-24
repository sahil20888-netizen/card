"""One HTML page, printed to PDF by any installed Chromium or Chrome."""
import datetime as dt
import html
import os
import pathlib
import shutil
import subprocess
import tempfile

from .model import ebit, odds
from .reading import reason

e = lambda x: html.escape(str(x))
rs = lambda x: "—" if x is None else f"₹{x:,.0f}"
cr = lambda x: "—" if x is None else f"₹{x:,.0f} Cr"
n0 = lambda x: "—" if x is None else f"{x:,.0f}"
pc = lambda x, k=1: "—" if x is None else f"{x:.{k}%}"
sg = lambda x: "—" if x is None else f"{x:+.1%}"
xx = lambda x: "—" if x is None else f"{x:.1f}×"
fy = lambda y: f"FY{y % 100}"

CSS = """
@page{size:A4;margin:14mm 13mm}*{box-sizing:border-box}
body{font:13px/1.5 system-ui,'Noto Sans','DejaVu Sans',sans-serif;color:#1c2430;max-width:780px;margin:0 auto;padding:18px;background:#fff}
h1{font-size:25px;margin:0}h2{font-size:18px;margin:30px 0 6px;border-top:2px solid #1c2430;padding-top:9px;break-after:avoid}
h3{font-size:13px;margin:16px 0 4px;color:#4a5668;break-after:avoid}p{margin:6px 0}small,.m{color:#5b6677;font-size:11.5px}
.row{display:flex;gap:10px;flex-wrap:wrap}.k{flex:1;min-width:120px;border:1px solid #d8dee7;border-radius:6px;padding:8px 11px;break-inside:avoid}
.k b{display:block;font-size:18px}.zone{flex:1.7;background:#eef6f2;border-color:#5fa58a}.zone b{font-size:23px}.up{color:#0b6b4f}.dn{color:#a3341f}
table{border-collapse:collapse;width:100%;margin:6px 0}td,th{padding:5px 7px;border-bottom:1px solid #e3e8ef;text-align:right;vertical-align:top}
th{font-weight:600;color:#4a5668;font-size:11.5px}td:first-child,th:first-child{text-align:left}tr{break-inside:avoid}
.l td,.l th{text-align:left}.hi td,.hi{background:#eef3f8;font-weight:600}
.note{border-left:3px solid #2f5d8a;background:#f3f7fb;padding:7px 11px;margin:8px 0;break-inside:avoid}.warn{border-color:#b7791f;background:#fdf7ea}
blockquote{margin:2px 0;color:#4a5668}svg{display:block;max-width:100%;break-inside:avoid}svg text{font:11px system-ui,'DejaVu Sans',sans-serif;fill:#1c2430}
.g{overflow-x:auto;break-inside:avoid}
"""


def bars(rows, fmt=n0, dark=-1, w=360, h=130):
    vals = [v for _, v in rows]
    hi, lo = max(vals + [0]), min(vals + [0])
    span, bw = (hi - lo) or 1, w / len(rows)
    y = lambda v: 16 + (hi - v) / span * (h - 48)
    s = f'<svg viewBox="0 0 {w} {h}" width="{w}" role="img">'
    dark = dark % len(rows)
    for i, (lab, v) in enumerate(rows):
        x, top, ht = i * bw + 5, min(y(v), y(0)), max(abs(y(v) - y(0)), 1)
        s += f'<rect x="{x:.1f}" y="{top:.1f}" width="{bw-10:.1f}" height="{ht:.1f}" rx="2" fill="{"#1f4e79" if i==dark else "#b9c6d4"}"/>'
        s += f'<text x="{x+bw/2-5:.1f}" y="{top-4 if v>=0 else top+ht+12:.1f}" text-anchor="middle">{fmt(v)}</text>'
        s += f'<text x="{x+bw/2-5:.1f}" y="{h-3}" text-anchor="middle" fill="#5b6677">{e(lab)}</text>'
    return s + "</svg>"


def band(low, mid, high, now, ext=None):
    """Where a multiple sits in its usual range."""
    pts = [x for x in (low, mid, high, now, ext) if x]
    lo, hi = min(pts) * .8, max(pts) * 1.1
    x = lambda v: 10 + (v - lo) / (hi - lo) * 500
    s = '<svg viewBox="0 0 520 58" width="520"><rect x="10" y="24" width="500" height="8" rx="4" fill="#e3e8ef"/>'
    s += f'<rect x="{x(low):.0f}" y="24" width="{x(high)-x(low):.0f}" height="8" fill="#8fb0cd"/>'
    for v in (low, mid, high):
        s += f'<line x1="{x(v):.0f}" x2="{x(v):.0f}" y1="22" y2="34" stroke="#4a5668"/><text x="{x(v):.0f}" y="47" text-anchor="middle">{v:.1f}</text>'
    if now:
        s += f'<circle cx="{x(now):.0f}" cy="28" r="5" fill="#b4530f"/><text x="{min(x(now),470):.0f}" y="15" text-anchor="middle">now {now:.1f}</text>'
    return s + "</svg>"


def lines(series):
    rows = [r for r in series if r[1]]
    hi, lo = max(r[1] for r in rows), min(r[1] for r in rows)
    x = lambda i: 5 + i / (len(rows) - 1) * 600
    y = lambda v: 10 + (hi - v) / ((hi - lo) or 1) * 130
    s = '<svg viewBox="0 0 610 172" width="610">'
    col = {1: "#9aa7b6", 2: "#0b6b4f", 3: "#d99a2b", 4: "#a3341f"}
    for i, r in enumerate(rows):
        if r[3]:
            s += f'<rect x="{x(i)-3:.1f}" y="148" width="6" height="6" fill="{col[r[3]]}"/>'
    for k, c, w in ((1, "#1c2430", 1.6), (2, "#2f7fbf", 1.4)):
        pts = " ".join(f"{x(i):.1f},{y(r[k]):.1f}" for i, r in enumerate(rows) if r[k] and lo * .9 <= r[k] <= hi * 1.1)
        s += f'<polyline points="{pts}" fill="none" stroke="{c}" stroke-width="{w}"/>'
    return s + f'<text x="5" y="169">{rows[0][0]}</text><text x="605" y="169" text-anchor="end">{rows[-1][0]}</text></svg>'


def table(head, rows, cls="", hi=()):
    s = f'<div class="g"><table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
    for i, r in enumerate(rows):
        s += f'<tr{" class=hi" if i in hi else ""}>' + "".join(f"<td>{c}</td>" for c in r) + "</tr>"
    return s + "</table></div>"


def tile(label, val, sub="", cls=""):
    return f'<div class="k {cls}"><small>{label}</small><b>{val}</b><small>{sub}</small></div>'


def zone_line(r):
    c, z = r["company"], r.get("zone")
    if r["withheld"]:
        return f"No zone: {r['withheld']}"
    if not z:
        return "No mean/median zone: the stock has under 24 months of usable record of its own."
    s = f"Its mean/median zone is {rs(z['low'])} to {rs(z['high'])}. "
    if z["side"] == "inside":
        return s + f"The price, {rs(c['price'])}, is already in it."
    s += f"The price, {rs(c['price'])}, is {z['side']} it and would have to {'rise' if z['gap'] > 0 else 'fall'} {abs(z['gap']):.0%} to enter."
    ks = {x["months"]: x for x in odds(z)}
    if ks:
        a, b = ks[min(ks)], ks[max(ks)]
        s += (f" In the back-test, stocks this far {z['side']} reached theirs within a year {a['reached']:.0%} of the time and within "
              f"{b['months'] // 12} years {b['reached']:.0%}; any stock moved that far {a['any_stock']:.0%} and {b['any_stock']:.0%} of the time.")
    return s


def zone_chart(r):
    c, z = r["company"], r["zone"]
    P = c["price"]
    lo, hi = min(z["low"], P) * .85, max(z["high"], P) * 1.12
    x = lambda v: 10 + (v - lo) / (hi - lo) * 600
    s = '<svg viewBox="0 0 620 78" width="620" role="img"><rect x="10" y="32" width="600" height="14" rx="3" fill="#e3e8ef"/>'
    s += f'<rect x="{x(z["low"]):.0f}" y="32" width="{max(x(z["high"]) - x(z["low"]), 3):.0f}" height="14" fill="#5fa58a"/>'
    s += f'<text x="{x(z["mid"]):.0f}" y="64" text-anchor="middle">mean/median zone {rs(z["low"])} to {rs(z["high"])}</text>'
    s += f'<line x1="{x(P):.0f}" x2="{x(P):.0f}" y1="25" y2="53" stroke="#b4530f" stroke-width="3"/><text x="{max(45, min(575, x(P))):.0f}" y="19" text-anchor="middle">price {rs(P)}</text>'
    return s + "</svg>"


def zone_section(r):
    z = r.get("zone")
    if not z:
        return ""
    names = dict(pe="P/E, cash taken out", ev="EV/EBITDA")
    rows = [(names[k], xx(r["today"][k]), xx(r["own"][k]["mean"]), rs(z["points"].get(f"{k}_mean")), xx(r["own"][k]["mid"]), rs(z["points"].get(f"{k}_median")), r["own"][k]["n"])
            for k in names if f"{k}_mean" in z["points"] or f"{k}_median" in z["points"]]
    o = "<h2>Return to mean and median</h2>" + zone_chart(r)
    o += table(["Multiple", "Today", "Its mean", "Price at mean", "Its median", "Price at median", "Months"], rows)
    if len(rows) > 1:
        o += "<p class=m>The zone runs from the lowest to the highest of these prices, on this year's earnings. Extremes (the outer 5% at each end) are pulled in before the mean is taken.</p>"
    else:
        o += "<p class=m>Only one multiple could be used, on this year's earnings.</p>"
    ks = odds(z)
    if ks:
        o += "<h3>How often stocks this far away got there</h3>" + table(["Within", "Reached the zone", "Any stock moving as far", "Cases"],
             [(f"{x['months'] // 12} year{'s' if x['months'] > 12 else ''}", f"{x['reached']:.0%}", f"{x['any_stock']:.0%}", x["n"]) for x in ks])
        d = 100 * (ks[-1]["reached"] - ks[-1]["any_stock"])
        o += f"<p class=m>Only the difference between the two columns is owed to the zone: {d:+.0f} points at the longest term, from few and overlapping years.</p>"
    return o + '<p class=m>A stock can also meet its zone because earnings fall and the zone comes down to it. Check that this year\'s earnings are normal.</p>'


def headline(r):
    c, t = r["company"], r.get("target")
    if r["withheld"]:
        return f"No fair value: {r['withheld']}"
    P, a, b = c["price"], r["fair_low"], r["fair_high"]
    if P < a:
        s = f"The price, {rs(P)}, is below every reading of fair value ({rs(a)} to {rs(b)})."
    elif P > b:
        s = f"The price, {rs(P)}, is above every reading of fair value ({rs(a)} to {rs(b)})."
    else:
        s = f"The price, {rs(P)}, is inside the range of fair value readings ({rs(a)} to {rs(b)})."
    if t:
        s += f" The one-year target is {rs(t['price'])}, a return of {sg(t['ret'])} with dividends against a {pc(t['hurdle'])} hurdle; the modelled chance of a loss is {t['loss']:.0%}."
    return s


def summary(r):
    c = r["company"]
    return f"{c['name']} ({c['symbol']}), valued {c['valued_on']}\n{zone_line(r)}\n" + (headline(r) if not r["withheld"] else "")


def render(r):
    c, t, rd = r["company"], r.get("target"), r["company"].get("reading", {})
    f, ty, H = r["forward"], r["this_year"], c["annual"]
    ops, z = c.get("opinions", []), r.get("zone")

    def notes(topic):
        return "".join(f'<div class="note"><b>Reviewer · {e(topic)}</b> {e(o["text"])}</div>' for o in ops if o.get("topic") == topic)
    o = [f"<p class=m>Valued {e(c['valued_on'])} · price of {e(c.get('price_date', c['valued_on']))}</p><h1>{e(c['name'])} <small>{e(c['symbol'])}</small></h1>"]
    o.append('<div class="row" style="margin:12px 0">' + tile("Mean/median zone", f"{rs(z['low'])} – {rs(z['high'])}" if z else "—", cls="zone") + tile("Price", rs(c["price"]))
             + tile("To reach the zone", ("in it" if z["side"] == "inside" else f"{z['gap']:+.0%}") if z else "—") + tile("One-year range", f"{rs(t['p10'])} – {rs(t['p90'])}" if t else "—", f"middle {rs(t['price'])}" if t else "") + "</div>")
    o.append(f"<p><b>{e(zone_line(r))}</b></p>" + zone_section(r))
    o.append("<h2>The year ahead</h2>" + f"<p>{e(headline(r))}</p><p class=m>Fair value is the price if the multiples return to their usual level. The target is where the price may be in a year, with only part of that gap closed.</p>")
    if r["checks"]:
        o.append('<div class="note warn"><b>Check before relying on this</b><br>' + "<br>".join(map(e, r["checks"])) + "</div>")

    co = rd.get("company", {})
    if co:
        o.append(f"<h2>The company</h2><p>{e(co.get('what',''))}</p>")
        if co.get("sells"):
            o.append(table(["What it sells", ""], [(f"<b>{e(a)}</b>", e(b)) for a, b in co["sells"]], "l"))
        if co.get("chain"):
            o.append("<h3>Value chain</h3><p>" + " → ".join(f"<b>{e(a)}</b> {e(b)}" for a, b in co["chain"]) + "</p>")
        for key, title in (("forces", "Five forces"), ("moat_sources", "Moat sources"), ("disruption", "Could it be disrupted?")):
            if co.get(key):
                o.append(f"<h3>{title}</h3>" + table(["", "Reading", "Evidence"], [tuple(map(e, x)) for x in co[key]], "l"))
        if co.get("moat"):
            o.append(f"<p><b>Moat: {e(co['moat'])}</b> {e(co.get('moat_why',''))}</p>")
    o.append("<h2>History</h2>")
    b, last = c["balance"], H[-1]
    net = b.get("cash", 0) + b.get("lt_deposits", 0) - b.get("debt", 0)
    o.append('<div class="row">' + tile("ROCE", pc(r["quality"]["roce"])) + tile("Net cash" if net >= 0 else "Net debt", cr(abs(net)), e(b.get("as_of", "")))
             + tile("EBIT margin", pc(ebit(last) / last["revenue"]), fy(last["fy"]))
             + tile("Interest cover", xx((last["pbt"] + last["interest"]) / last["interest"]) if last.get("interest") and "pbt" in last else "—") + "</div>")
    o.append('<div class="row"><div><h3>Revenue, ₹ Cr</h3>' + bars([(fy(a["fy"]), a["revenue"]) for a in H[-5:]]) + "</div><div><h3>Net profit, ₹ Cr</h3>"
             + bars([(fy(a["fy"]), a["pat"]) for a in H[-5:]]) + "</div></div>")
    if r["quality"]["tests"]:
        o.append("<h3>Does the record show a moat?</h3>" + table(["Test", "Its record", "Passed"], [(e(a), e(x), "Yes" if y else "No") for a, x, y in r["quality"]["tests"]], "l"))
    if c.get("break_fy"):
        o.append(f"<p>The business changed: only {fy(c['break_fy'])} onward sets its ranges. {e(c.get('break_why',''))}</p>")

    if c.get("peers"):
        o.append("<h2>Peers</h2>")
        used = set(r["peers"]["pe"].get("used", [])) | set(r["peers"]["ev"].get("used", []))
        rows = [(e(p.get("name") or p["symbol"]) + (" <small>(dropped)</small>" if p.get("drop") else ""), xx(p.get("pe")), xx(p.get("ev_ebitda")),
                 "yes" if p["symbol"] in used else "", p.get("weight", 1)) for p in c["peers"]]
        o.append(table(["Trailing, cash in", "P/E", "EV/EBITDA", "Among the closest", "Weight"], rows))
        for k, nm in (("pe", "P/E"), ("ev", "EV/EBITDA")):
            p = r["peers"][k]
            if p.get("median"):
                o.append(f"<p class=m>{nm}: {p['passed']} pass; median {p['median']:.1f}× at a {p['premium']:.2f}× usual premium. {'Counted in the fair value.' if p['counted'] else 'Under six, so a check only.'}</p>")
        o.append(notes("peers"))
    s = r["shareholding"]
    if s["rows"]:
        o.append("<h2>Shareholding</h2>" + "".join(f'<div class="note warn">{e(x)}</div>' for x in s["flags"]))
        o.append(table(["Quarter", "Promoter", "Pledged", "FIIs", "DIIs", "Others"], [(x["end"][:7], pc(x["promoter"]), pc(x.get("pledged")), pc(x["fii"]), pc(x["dii"]),
                 pc(1 - x["promoter"] - x["fii"] - x["dii"])) for x in s["rows"]]) + "<p class=m>Not counted in the value.</p>")

    o.append("<h2>Guidance</h2>")
    gs = rd.get("guidance", [])
    if not gs:
        o.append("<p>No management statement has been read in, so the forecast runs on the company's own record.</p>")
    for g in sorted(gs, key=lambda g: g not in r["guidance_used"]):
        on = g in r["guidance_used"]
        o.append(f'<div class="k" style="margin:6px 0"><b style="font-size:13px">{e(g.get("label") or g["metric"])} · {fy(g["fy"]) if g.get("fy") else "no year given"} · {e(g.get("said",""))}</b>'
                 f'<blockquote>“{e(g.get("quote",""))}” {e(g.get("speaker",""))}, {e(g.get("source",""))}</blockquote><small>{"<b style=display:inline;font-size:11.5px>Sets the forward path.</b>" if on else e(reason(g))}</small></div>')
    if rd.get("refused"):
        o.append("<h3>What management would not say</h3>" + table(["Asked", "Answer"], [(e(x["label"]), f"“{e(x['quote'])}” {e(x.get('source',''))}") for x in rd["refused"]], "l"))
    o.append(notes("guidance"))
    tr = r["track_record"]
    if tr["items"]:
        o.append(f"<h2>Track record</h2><p><b>{tr['hit']} of {tr['hit']+tr['missed']} judged promises met or beaten; {tr['open']} open.</b></p>")
        o.append(table(["Said", "Outcome", "Verdict"], [(f"{e(p['label'])}<br><small>“{e(p.get('quote',''))}” {e(p.get('source',''))}</small>", e(p.get("outcome", "Not reported yet")), p["verdict"]) for p in tr["items"]], "l"))
    if rd.get("split"):
        tot = sum(x["revenue"] for x in rd["split"])
        o.append("<h2>Revenue split</h2>" + table(["Part", "Share", "Revenue"], [(e(x["part"]), pc(x["revenue"] / tot), cr(x["revenue"])) for x in rd["split"]]))

    o.append(f"<h2>This year</h2><p>{ty['quarters_reported']} of 4 quarters of {fy(ty['fy'])} reported." + (f" Growth so far {sg(ty['ytd_growth'])}; EBITDA margin {pc(ty['ytd_margin'])} against {pc(ty['ytd_margin_prev'])} a year earlier." if "ytd_growth" in ty else "") + "</p>")
    o.append(table(["₹ Cr", "Quarters point to", "Range", "Guided", "Used"], [
        ("Revenue", n0(ty["rev_quarters"]), " – ".join(map(n0, ty["rev_range"])), n0(ty.get("rev_guided")), f"<b>{n0(ty['revenue'])}</b>"),
        ("EBITDA", n0(ty["ebitda_quarters"]), " – ".join(map(n0, ty["ebitda_range"])), n0(ty.get("ebitda_guided")), f"<b>{n0(ty['ebitda'])}</b>")]))
    o.append("<h2>Forward</h2>")
    L = lambda k, fn, hist=lambda a: None: [fn(hist(last)) if hist(last) is not None else "—"] + [fn(x[k]) for x in f[:3]]
    o.append(table(["₹ Cr", fy(last["fy"])] + [f"{fy(x['fy'])}<br><small>{x['basis']}</small>" for x in f[:3]], [
        ["Revenue"] + L("revenue", n0, lambda a: a["revenue"]), ["Growth"] + L("growth", pc),
        ["EBITDA"] + L("ebitda", n0, lambda a: a["ebitda"]), ["Depreciation"] + L("depreciation", n0, lambda a: a.get("depreciation")),
        ["EBIT margin"] + L("ebit_margin", pc, lambda a: ebit(a) / a["revenue"]), ["Other income"] + L("other_income", n0, lambda a: a.get("other_income")),
        ["Finance cost"] + L("interest", n0, lambda a: a.get("interest")), ["Profit before tax"] + L("pbt", n0, lambda a: a.get("pbt")),
        ["Tax rate"] + L("tax_rate", pc), ["Profit after tax"] + L("pat", n0, lambda a: a["pat"]), ["EPS, ₹"] + L("eps", lambda v: f"{v:.2f}")], hi=(0, 9, 10)))
    o.append("<h3>Growth used, year by year (%)</h3>" + bars([(str(x["fy"] % 100), x["growth"] * 100) for x in f], lambda v: f"{v:.1f}", 0, 620, 110))
    o.append(notes("earnings"))

    o.append("<h2>Valuation</h2>")
    if r["withheld"]:
        o.append(f"<p><b>{e(r['withheld'])}</b></p>")
    names = dict(pe="P/E, cash taken out", ev="EV/EBITDA")
    if r["routes"]:
        rows = [(names[k], xx(x["usual"]), rs(x["own"]), rs(x["peers"]), pc(x["own_weight"], 0), "—" if r["withheld"] else f"<b>{rs(x['value'])}</b>") for k, x in r["routes"].items()]
        o.append(table(["Route", "Usual multiple", "Own record gives", "Peers give", "Own weight", "Value"], rows))
    if r.get("fair_value"):
        o.append(f"<p>Fair value: ({' + '.join(rs(x['value']) for x in r['routes'].values())}) ÷ {len(r['routes'])} = <b>{rs(r['fair_value'])}</b></p>")
    o.append(f"<p>Earnings power with no growth: {rs(r['earnings_power'])}, a check only.</p>")
    for k in ("pe", "ev"):
        w = r["own"][k]
        if w:
            o.append(f"<h3>{names[k]}: own range, {w['n']} months{' since ' + e(w['since']) if w['since'] else ''}</h3>" + band(w["low"], w["mid"], w["high"], r["today"][k]))
    o.append(notes("valuation"))
    k = r["capital"]
    o.append(f"<p>Cost of equity {pc(k['ke'])} = {pc(k['rf'])} risk-free + {k['beta']:.2f} beta × {pc(k['erp'])} premium. Cost of capital {pc(k['wacc'])}.</p>")

    p = r["priced_in"]
    if p:
        o.append("<h2>What the price assumes</h2>" + table(["", "Price needs", "Last year", "Its record"], [
            ("Revenue growth a year, ten years", pc(p["growth"]) if p["growth"] is not None else "outside −20% to 80%", sg(ty["growth"]) + " (this year)", pc(p["own_growth"])),
            ("Operating margin, every year", pc(p["margin"]) if p["margin"] is not None else "no margin reaches it", pc(p["last_margin"]), f"{pc(p['median_margin'])} median, {pc(p['best_margin'])} best ({fy(p['best_fy'])})")]))
        o.append(f"<p class=m>Growth is solved at the forecast's margins ({pc(p['margin_now'])} now, {pc(p['margin_end'])} by {fy(f[-1]['fy'])}), then {pc(r['long_run']['terminal_growth'])} a year.</p>")
    if t:
        o.append("<h2>Target</h2>" + '<div class="row">' + tile("Bad year (1 in 10)", rs(t["p10"])) + tile("Middle", rs(t["price"]), sg(t["ret"])) + tile("Good year (1 in 10)", rs(t["p90"])) + tile("Chance of a loss", f"{t['loss']:.0%}") + "</div>")
        o.append(f"<p>Half the runs end between {rs(t['p25'])} and {rs(t['p75'])}. The return {'meets' if t['ret'] >= t['hurdle'] else 'does not meet'} the {pc(t['hurdle'])} hurdle.</p>")
        o.append('<div class="note warn"><b>How far to trust this.</b> In a back-test on 168 stocks over 2018 to 2026, without guidance or peers, targets were no closer '
                 "than today's price and did not pick winners. The bad-to-good range held 83% of the time against 80% promised, so use the range, not the middle. See BACKTEST.md.</div>")
        rows = []
        for key, l in t["legs"].items():
            rows.append((names[key], f"₹{l['base']:.1f} a share" if key == "pe" else cr(l["base"]), xx(l["now"]), xx(l["usual"]), pc(l["keep"], 0), xx(l["exit"]), rs(l["value"])))
        o.append(table(["Route", "Next 12 months", "Today", "Usual", "Gap kept", "In a year", "Value"], rows))
        o.append(f"<p>If the multiple went all the way back to its usual level: {rs(t['full_reversion'])}.</p>")
        g = t["grid"]
        o.append(f"<h3>Margin against {'P/E' if g['lead']=='pe' else 'EV/EBITDA'} a year on</h3>" + table(["EBIT margin"] + [xx(x) for x in g["cols"]],
                 [[pc(m)] + [f"{rs(v)}<br><small>{sg((v + t['dps']) / c['price'] - 1)}</small>" for v in vs] for m, vs in g["rows"]], hi=(2,)))
        o.append(f"<p class=m>Each point of margin moves the target by about {rs(t['grid']['per_point'])}.</p>")
        o.append("<h3>What the year must bring</h3>" + table(["For a return of", "Price in a year", "Margin, multiple held", "or multiple, margin held"],
                 [(pc(x["ret"]), rs(x["price"]), pc(x["margin"]), xx(x["multiple"])) for x in t["bring"]]))
        o.append("<h3>Pay up to</h3>" + table(["For a return of", "Price today"], [(pc(a), rs(b)) for a, b in t["pay_up_to"]]))
        if r.get("aspiration"):
            a = r["aspiration"]
            o.append(f"<p>If management's hoped-for {pc(a['growth'],0)} growth came true, the target would be {rs(a['target'])}. Shown only. “{e(a['quote'])}” {e(a['source'])}</p>")
        o.append(notes("target"))
    s = c.get("trend")
    if s:
        o.append(f"<h2>Price trend</h2><p><b>Stage {s['stage']}, {s['name']}</b> since {s['since']} ({s['weeks']} weeks). Price is {sg(s['vs_ma'])} from its 30-week average ({rs(s['ma'])}); strength against the Nifty 50 {sg(s['strength'])}.</p>" + lines(s["series"]))
        o.append("<p class=m>Black: weekly close. Blue: 30-week average. Strip: stage. After Weinstein (1988). Not counted in the value.</p>")
    o.append("<h2>What to watch</h2><p>" + "<br>".join(map(e, watch(r))) + "</p>")
    o.append(f"<h2>Notes</h2><p class=m>Financials: {e(c.get('source','entered by hand'))}. Shares {c['shares']:.2f} Cr. Price path of 10,000 runs, fixed seed."
             + "".join(f"<br>{e(x)}" for x in c.get("to_check", []) if not b.get("reviewed")) + "</p>")
    o.append("<p class=m>Not investment advice. A mechanical model with judgement-set rules; check the inputs before deciding anything.</p>")
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>{e(c["name"])} valuation</title><style>{CSS}</style><body>' + "\n".join(o) + "</body></html>"


def watch(r):
    f, ty, out = r["forward"], r["this_year"], []
    ym = f" So far this year: {pc(ty['ytd_margin'])}." if "ytd_margin" in ty else ""
    out.append(f"1. EBITDA margin near {pc(f[1]['ebitda']/f[1]['revenue'])} in {fy(f[1]['fy'])}.{ym}")
    out.append(f"2. Revenue growth near {pc(f[1]['growth'])} in {fy(f[1]['fy'])}." + (f" So far this year: {pc(ty['ytd_growth'])}." if "ytd_growth" in ty else ""))
    return out


def chrome():
    for x in (os.environ.get("CHROME"), "chromium", "google-chrome", "chromium-browser", "chrome", "/opt/pw-browsers/chromium",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"):
        if x and shutil.which(x):
            return shutil.which(x)
    return None


def write(r, folder, pdf=True):
    c = r["company"]
    folder = pathlib.Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    h = folder / f"{c['symbol']}-{c['valued_on']}.html"
    h.write_text(render(r), encoding="utf-8")
    exe = chrome() if pdf else None
    if not exe:
        return h
    p = h.with_suffix(".pdf")
    with tempfile.TemporaryDirectory() as tmp:
        root = ["--no-sandbox"] if hasattr(os, "geteuid") and os.geteuid() == 0 else []
        subprocess.run([exe, "--headless", *root, "--disable-gpu", f"--user-data-dir={tmp}", "--no-pdf-header-footer",
                        f"--print-to-pdf={p}", h.as_uri()], check=True, capture_output=True, timeout=120)
    return p
