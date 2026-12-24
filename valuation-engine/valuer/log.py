"""A record of each valuation made, scored a year later against what happened.

One line of JSON per valuation, only ever added to. The rules on what counts are fixed here, before any outcome is known.
"""
import datetime as dt
import hashlib
import json
import math
import pathlib
from statistics import median

from . import nse

PATH = pathlib.Path(__file__).parents[1] / "log" / "valuations.jsonl"
HORIZON = 365
LATE = 7            # days between the valuation date and the logging of it; later is hindsight
GAP = 90            # days before the same stock counts again
ENOUGH = 30


def entry(r, now=None):
    c, t = r["company"], r.get("target")
    now = now or dt.datetime.now(dt.timezone.utc)
    code = b"".join(f.read_bytes() for f in sorted(pathlib.Path(__file__).parent.glob("*.py")) if f.name in ("model.py", "history.py", "trend.py"))
    e = dict(logged=now.isoformat(timespec="seconds"), symbol=c["symbol"], name=c.get("name"), valued_on=c["valued_on"],
             price_date=c.get("price_date", c["valued_on"]), price=c["price"], fair=r.get("fair_value"), withheld=r["withheld"],
             guidance=len(r["guidance_used"]), read=bool(c.get("reading")), peers=any(p.get("counted") for p in r["peers"].values()),
             checks=len(r["checks"]), price_warning=bool(c.get("price_warning")), engine=hashlib.sha256(code).hexdigest()[:10])
    z = r.get("zone")
    if z:
        e.update(zone_low=z["low"], zone_high=z["high"], zone_side=z["side"])
    if t:
        e.update({k: t[k] for k in ("p10", "p25", "p75", "p90", "loss", "hurdle", "dps")}, target=t["price"])
    return {k: round(v, 4) if isinstance(v, float) else v for k, v in e.items()}


def add(r, path=PATH):
    """Write the valuation down. Returns the entry, or None if the same one is already the stock's latest."""
    e = entry(r)
    same = lambda x: {k: v for k, v in x.items() if k != "logged"}
    old = [x for x in read(path) if x["symbol"] == e["symbol"]]
    if old and same(old[-1]) == same(e):
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return e


def read(path=PATH):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def sort_out(entries):
    """(counted, [(entry, why not)]). The day's last run stands; then one per stock every 90 days."""
    out, no, last = [], [], {}
    final = {}
    for e in entries:
        k = (e["symbol"], e["valued_on"])
        if k in final:
            no.append((final[k], "replaced by a later run for the same day"))
        final[k] = e
    for e in sorted(final.values(), key=lambda e: e["valued_on"]):
        day = dt.date.fromisoformat(e["valued_on"])
        if e.get("target") is None:
            no.append((e, "no target was given"))
        elif (dt.date.fromisoformat(e["logged"][:10]) - day).days > LATE:
            no.append((e, "logged after the fact"))
        elif e.get("price_warning"):
            no.append((e, "its price history was already in doubt"))
        elif e["symbol"] in last and (day - last[e["symbol"]]).days < GAP:
            no.append((e, f"within {GAP} days of one already counted"))
        else:
            last[e["symbol"]] = day
            out.append(e)
    return out, no


def price_on(symbol, start, day):
    """Close on the last trading day up to `day`, the Nifty's close, and the month-ends between: per share held at `start`."""
    got = nse.last_trading(day)
    if not got or symbol not in got[1]:
        return None, got and got[1].get("^NIFTY50"), []
    adj = nse.adjusted_months(symbol, start, day)
    if adj is None:
        raise ValueError("splits since then could not be checked")
    ratio = math.prod(k for x, k in adj[1] if start.isoformat() < x <= got[0].isoformat())
    whole = math.prod(k for x, k in adj[1] if x > start.isoformat())    # Yahoo's prices are on the last day's basis
    path = [(m, p * whole) for m, p in adj[0] if m > start.isoformat()]
    return got[1][symbol] * ratio, got[1].get("^NIFTY50"), path


def outcome(e, today, fetch=price_on):
    """The entry with its price a year on; or so far, marked not due."""
    start = dt.date.fromisoformat(e["price_date"])
    due = dt.date.fromisoformat(e["valued_on"]) + dt.timedelta(days=HORIZON)
    x = dict(e, due=due.isoformat(), is_due=due <= today)
    try:
        x["after"], n1, path = fetch(e["symbol"], start, min(due, today))
        x["met"] = met(e, fetch(e["symbol"], start, today)[2] if due < today else path)
        n0 = (nse.last_trading(start) or (0, {}))[1].get("^NIFTY50") if fetch is price_on else None
        x["nifty"] = n1 / n0 - 1 if n0 and n1 else None
        if x["after"] is None:
            x["problem"] = "no NSE price: renamed, merged, suspended or delisted"
    except (OSError, KeyError, TypeError, ValueError) as err:
        x["after"], x["problem"] = None, f"price not available: {err}"
    return x


def met(e, path):
    """First month-end within three years at which the price stood at the zone it was logged with."""
    if "zone_low" not in e:
        return "—"
    if e["zone_side"] == "inside":
        return "was in it"
    for m, p in path[:36]:
        if (p >= e["zone_low"]) if e["zone_side"] == "below" else (p <= e["zone_high"]):
            return m[:7]
    return "not yet" if len(path) < 36 else "no"


def zone(x):
    return f"{x['zone_low']:,.0f}–{x['zone_high']:,.0f}" if "zone_low" in x else "—"


def tally(xs):
    """The same questions the back-test asks."""
    err = lambda k: median(abs(math.log(x["after"] / max(x[k], .02 * x["price"]))) for x in xs)
    share = lambda f: sum(map(f, xs)) / len(xs)
    return dict(n=len(xs), target=err("target"), today=err("price"), inside=share(lambda x: x["p10"] <= x["after"] <= x["p90"]),
                half=share(lambda x: x["p25"] <= x["after"] <= x["p75"]), loss=share(lambda x: x["loss"]), fell=share(lambda x: x["after"] < x["price"]))


def report(entries, today=None, fetch=price_on):
    today = today or dt.date.today()
    counted, no = sort_out(entries)
    xs = [outcome(e, today, fetch) for e in counted]
    done = [x for x in xs if x["is_due"] and x["after"]]
    stuck = [x for x in xs if x["is_due"] and not x["after"]]
    wait = [x for x in xs if not x["is_due"]]
    rs, pc = lambda v: "—" if v is None else f"₹{v:,.0f}", lambda v: "—" if v is None else f"{v:+.0%}"
    o = [f"# Valuation log, {today}", "", f"{len(entries)} logged: {len(done)} scored, {len(wait)} waiting, {len(stuck)} due but with no price, {len(no)} not counted."]
    if done:
        o += ["", "## Scored", "", "| Stock | Valued | Price | Zone, ₹ | Zone reached | Bad to good year | Target | A year on | Return | Nifty | In range |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for x in done:
            o.append(f"| {x['symbol']} | {x['valued_on']} | {rs(x['price'])} | {zone(x)} | {x['met']} | {rs(x['p10'])} to {rs(x['p90'])} | {rs(x['target'])} | {rs(x['after'])} | "
                     f"{pc(x['after'] / x['price'] - 1)} | {pc(x['nifty'])} | {'yes' if x['p10'] <= x['after'] <= x['p90'] else 'no'} |")
        groups = [("All", done), ("With guidance", [x for x in done if x["guidance"]]), ("Without guidance", [x for x in done if not x["guidance"]]),
                  ("With peers", [x for x in done if x["peers"]]), ("Without peers", [x for x in done if not x["peers"]])]
        o += ["", "| | Count | Target's error | Today's price's error | In range (80% promised) | Middle half (50%) | Loss chance given | Fell |", "|---|---|---|---|---|---|---|---|"]
        for n, g in groups:
            if g:
                t = tally(g)
                o.append(f"| {n} | {t['n']} | {t['target']:.3f} | {t['today']:.3f} | {t['inside']:.0%} | {t['half']:.0%} | {t['loss']:.0%} | {t['fell']:.0%} |")
        if len(done) < ENOUGH:
            o += ["", f"Too few to conclude anything: wait for at least {ENOUGH}, valued at different times. Stocks valued together rise and fall together."]
    if wait:
        o += ["", "## Waiting", "", "| Stock | Valued | Due | Price then | Now | So far | Zone, ₹ | Zone reached | Bad to good year | Guidance | Peers |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for x in wait:
            o.append(f"| {x['symbol']} | {x['valued_on']} | {x['due']} | {rs(x['price'])} | {rs(x['after'])} | {pc(x['after'] / x['price'] - 1) if x['after'] else '—'} | {zone(x)} | {x.get('met', '—')} | "
                     f"{rs(x['p10'])} to {rs(x['p90'])} | {'yes' if x['guidance'] else 'no'} | {'yes' if x['peers'] else 'no'} |")
    if stuck:
        o += ["", "## Due, but needs a look", "", "Do not ignore these: companies that vanish are often the worst results.", ""] + [f"- {x['symbol']}, valued {x['valued_on']}: {x['problem']}" for x in stuck]
    if no:
        o += ["", "## Not counted", ""] + [f"- {e['symbol']}, valued {e['valued_on']}: {why}" for e, why in no]
    o += ["", "Prices exclude dividends. Splits and bonuses are allowed for; demergers are not, so check a sudden fall by hand."]
    return "\n".join(o) + "\n"
