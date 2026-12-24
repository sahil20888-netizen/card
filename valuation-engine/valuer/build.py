"""Assemble one company file: financials + prices + own multiples + peers."""
import datetime as dt
import json
import math
import pathlib
from statistics import median

from . import history, model, nse, screener, trend


def load(path):
    return json.loads(pathlib.Path(path).read_text())


def ratios(c):
    a, xs = c["annual"][-1], c["annual"]
    p = xs[-4] if len(xs) > 3 else xs[0]
    n = a["fy"] - p["fy"]
    eq = a.get("equity") or 0
    return dict(roe=a["pat"] / eq if eq > 0 else None, margin=model.ebit(a) / a["revenue"],
                debt_equity=a.get("borrowings", 0) / eq if eq > 0 else None,
                growth=(a["revenue"] / p["revenue"]) ** (1 / n) - 1 if n and p["revenue"] > 0 else None,
                log_mcap=math.log(c["price"] * c["shares"]))


def ttm(c):
    """Last four quarters where they are all there, else the last full year."""
    q = sorted(c.get("quarters", []), key=lambda x: x["end"])[-4:]
    kept = 1 - c.get("minority_share", 0)
    a = c["annual"][-1]
    if len(q) == 4 and q[-1]["end"] > f"{a['fy']}-03-31" and all(x.get("pat") is not None for x in q):
        return dict(eps=sum(x["pat"] for x in q) * kept / c["shares"], ebitda=sum(x["ebitda"] for x in q))
    return dict(eps=a["pat"] * kept / c["shares"], ebitda=a["ebitda"])


def complete(c, peers=(), day=None, years=10, prices=True, aliases=()):
    """Fill prices, beta, stage, own multiples, ratios, peers and the usual premium. Never overwrites a given beta or range."""
    day = day or dt.date.today()
    c.setdefault("valued_on", day.isoformat())
    day = model.d(c["valued_on"])
    if prices:
        weekly = nse.panel(nse.fridays(day, 105))
        wk, ix = nse.column(weekly, c["symbol"], aliases), nse.column(weekly, "^NIFTY50")
        if not wk:
            raise ValueError(f"No NSE price for {c['symbol']}")
        c["price"], c["price_date"] = wk[-1][1], wk[-1][0]
        c["trend"] = trend.stage(wk, ix)
        b = trend.beta(wk, ix)
        if b:
            c.setdefault("beta", round(b, 2))
        months, events = monthly(c["symbol"], day, years, aliases)
        bad = mismatch(c["symbol"], months, events, day, aliases)
        if bad:
            c.setdefault("to_check", []).append(bad)
            c["price_warning"] = bad
    c["ratios"], c["trailing"] = ratios(c), ttm(c)
    if prices:
        ty = provisional(c)
        h = history.series(c, months, ty, events)
        c["multiple_history"] = dict(pe=h["pe"], ev=h["ev"])
    rows, pe_h, ev_h = [], [], []
    old = {p["symbol"]: p for p in c.get("peers", [])}
    for p in peers:
        if prices:
            px = nse.column(weekly, p["symbol"])
            if px:
                p["price"] = px[-1][1]
        t, r = ttm(p), ratios(p)
        b = p["balance"]
        ev = p["price"] * p["shares"] - b["cash"] + b["debt"] + b.get("minority", 0)
        row = dict(symbol=p["symbol"], name=p["name"], **r, pe=p["price"] / t["eps"] if t["eps"] > 0 else None,
                   ev_ebitda=ev / t["ebitda"] if t["ebitda"] > 0 and ev > 0 and p.get("kind") != "lender" else None)
        row.update({k: old.get(p["symbol"], {}).get(k) for k in ("weight", "drop", "keep", "why") if k in old.get(p["symbol"], {})})
        rows.append(row)
        if prices:
            pm, pe = monthly(p["symbol"], day, years)
            s = history.series(p, pm, events=pe)
            pe_h.append(s["trailing_pe"])
            ev_h.append(s["trailing_ev"])
    if rows:
        c["peers"] = rows
        if prices:
            a, na = history.premium(h["trailing_pe"], pe_h)
            b, nb = history.premium(h["trailing_ev"], ev_h)
            c["premium"] = dict(pe=a, ev_ebitda=b, months=max(na, nb))
    return c


def monthly(symbol, day, years, aliases=()):
    """Adjusted month-ends and the splits and bonuses in them: Yahoo, or NSE's raw files with splits spotted by the fall."""
    try:
        got = nse.adjusted_months(symbol, day - dt.timedelta(days=int(365.25 * years)), day)
        if got and got[0]:
            return got
    except (OSError, KeyError, TypeError, ValueError):
        pass
    events = []
    raw = nse.column(nse.panel(nse.month_ends(day, years)), symbol, aliases)
    return trend.adjust(raw, events), sorted(events)


def mismatch(symbol, months, events, day, aliases=()):
    """A sentence if the adjusted history does not tie back to NSE's own closes; a wrong one makes every past multiple wrong."""
    have = dict(months)
    for back in (1, 3, 5):
        end = dt.date(day.year - back, 7, 1) - dt.timedelta(days=1)
        got = nse.last_trading(end)
        raw = got and next((got[1][s] for s in (symbol, *aliases) if s in got[1]), None)
        if raw and end.isoformat() in have:
            r = have[end.isoformat()] * math.prod(k for x, k in events if x > end.isoformat()) / raw
            if abs(r - 1) > .15:
                return (f"The price history is {r:.2f} times NSE's own in June {end.year}. A demerger or rights issue explains a modest gap; "
                        "otherwise a split is recorded wrongly and the usual multiples cannot be trusted.")


def provisional(c):
    """The forecast for the year in progress, needed to price that year's months."""
    R = {**model.RULES, **c.get("rules", {})}
    last = c["annual"][-1]
    gg, mg, _ = model.guidance_path(c, last)
    ty = model.this_year(c, last, gg, mg)
    return model.forward(c, R, ty, gg, mg)[0][0]
