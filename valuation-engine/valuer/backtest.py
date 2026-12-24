"""Would the targets have been right? Value many stocks on past dates with only what was known then, and look a year on.

    python3 -m valuer backtest --collect     download (resumes where it stopped)
    python3 -m valuer backtest               run and write out/BACKTEST.md
"""
import collections
import csv
import datetime as dt
import io
import json
import math
import pathlib
import zipfile
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from statistics import mean, median, stdev

from . import build, history, model, nse, screener

STORE = nse.CACHE / "backtest"
YEARS = range(2018, 2026)                      # valued each 30 June, checked the next 30 June
INSURERS = {"SBILIFE", "HDFCLIFE", "ICICIPRULI", "ICICIGI", "GICRE", "NIACL"}
MIN_YEARS = 3


# ------------------------------------------------------------------ data
def universe(size):
    """The most traded shares of late June 2018, as NSE listed them then, with today's symbol for each."""
    f = STORE / "universe.json"
    if f.exists():
        got = json.loads(f.read_text())
        if len(got) >= size:
            return got[:size]
    turn = collections.Counter()
    for day in (27, 28, 29):
        z = zipfile.ZipFile(io.BytesIO(nse.get(f"{nse.HOST}/content/historical/EQUITIES/2018/JUN/cm{day}JUN2018bhav.csv.zip")))
        for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode())):
            if r["SERIES"] in ("EQ", "BE") and r["ISIN"].startswith("INE"):      # INF is funds and ETFs
                turn[r["SYMBOL"]] += float(r["TOTTRDVAL"])
    ren = {}
    for r in csv.reader(io.StringIO(nse.get(f"{nse.HOST}/content/equities/symbolchange.csv").decode("utf-8", "replace"))):
        if len(r) >= 4:
            try:
                when = dt.datetime.strptime(r[3].strip(), "%d-%b-%Y").date()
            except ValueError:
                continue
            if when > dt.date(2018, 6, 29):
                ren[r[1].strip()] = (r[2].strip(), when)
    out = []
    for s, _ in turn.most_common(max(size, 400)):
        now, hops = s, 0
        while now in ren and hops < 5:
            now, hops = ren[now][0], hops + 1
        out.append([s, now])
    STORE.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out))
    return out[:size]


def collect_one(pair):
    then, now = pair
    f = STORE / f"{then}.json"
    if f.exists():
        return None
    out = dict(symbol=then, now=now)
    try:
        c = screener.fetch(now)
        out["company"] = {k: c.get(k) for k in ("name", "annual", "quarters", "shares", "kind", "minority_share")}
    except (ValueError, KeyError, IndexError, ZeroDivisionError) as e:
        out["error"] = f"financials: {e}"
    if "company" in out and out["company"]["kind"] != "lender":
        try:
            got = nse.adjusted_months(now, dt.date(2014, 4, 1), dt.date(2026, 12, 23))
        except (KeyError, TypeError, ValueError):
            got = None
        if got and got[0]:
            out["months"], out["events"] = got
        else:
            out["error"] = "no price history"
    f.write_text(json.dumps(out))
    return out.get("error")


def collect(size, workers=3):
    todo = [p for p in universe(size) if not (STORE / f"{p[0]}.json").exists()]
    with ThreadPoolExecutor(workers) as ex:
        for i, e in enumerate(ex.map(collect_one, todo), 1):
            if i % 20 == 0 or i == len(todo):
                print(f"{i} of {len(todo)}", flush=True)


def load(size):
    out = []
    for then, now in universe(size):
        f = STORE / f"{then}.json"
        if f.exists():
            out.append(json.loads(f.read_text()))
    return out


# ------------------------------------------------------------------ one stock on one date
def as_of(rec, day, quarters=False):
    """The company file as it could have been written that day. None if there was too little to go on."""
    c = rec["company"]
    prices = [(m, p) for m, p in rec["months"] if m <= day.isoformat()]
    last_fy = model.fy_of(day) - 1               # by 30 June the March accounts are out
    annual = [a for a in c["annual"] if a["fy"] <= last_fy]
    if len(annual) < MIN_YEARS or annual[-1]["fy"] != last_fy or not annual[-1].get("shares"):
        return None
    if not prices or (day - model.d(prices[-1][0])).days > 35:
        return None
    basis = history.todays_basis(c["annual"], rec["events"], c["shares"])
    annual = [{**a, "shares": basis[a["fy"]]} if a.get("shares") else a for a in annual]
    a = annual[-1]
    out = dict(symbol=rec["symbol"], valued_on=day.isoformat(), price=prices[-1][1], shares=a["shares"], annual=annual,
               quarters=[q for q in c["quarters"] if q["end"] <= (day - dt.timedelta(days=46)).isoformat()] if quarters else [],
               minority_share=c.get("minority_share") or 0, beta=1.0,
               balance=dict(cash=a.get("cash") or 0, debt=a.get("borrowings") or 0))
    h = history.series(out, prices, build.provisional(out))
    out["multiple_history"] = dict(pe=h["pe"], ev=h["ev"])
    return out


def later_price(rec, day):
    end = (day + dt.timedelta(days=368)).isoformat()
    start = (day + dt.timedelta(days=330)).isoformat()
    got = [p for m, p in rec["months"] if start <= m <= end]
    return got[-1] if got else None


def test_one(rec):
    rows = []
    days = [(dt.date(y, 6, 30), False) for y in YEARS] + [(dt.date(2025, 11, 30), q) for q in (True, False)]
    for day, quarters in days:
        try:
            c = as_of(rec, day, quarters)
            if not c:
                continue
            r = model.value(c, dict(runs=2000))
        except (model.CannotValue, ZeroDivisionError, OverflowError):
            continue
        row = dict(symbol=rec["symbol"], day=day.isoformat(), quarters=quarters, price=c["price"], after=later_price(rec, day))
        z = r.get("zone")
        if z:
            row["zone"] = {k: z[k] for k in ("low", "high", "mid", "side", "gap")}
        row["path"] = [p for m, p in rec["months"] if m > (day + dt.timedelta(days=5)).isoformat()][:36]
        t = r.get("target")
        if t:
            row.update(target=t["price"], fair=r["fair_value"], full=t["full_reversion"], p10=t["p10"], p25=t["p25"], p75=t["p75"],
                       p90=t["p90"], loss=t["loss"], checks=len(r["checks"]))
            row["legs"] = {k: (l["now"], l["usual"]) for k, l in t["legs"].items()}
            row["still"] = mean(((l["base"] * l["now"] + r["cash_per_share"]) if k == "pe" else
                                 (l["base"] * l["now"] + r["bridge"]) / c["shares"]) for k, l in t["legs"].items())
        row["today"] = r["today"]
        fc = r["forward"][0]
        act = next((a for a in rec["company"]["annual"] if a["fy"] == fc["fy"]), None)
        if act:
            row["fc"] = dict(rev=fc["revenue"], ebitda=fc["ebitda"], pat=fc["pat"])
            row["act"] = dict(rev=act["revenue"], ebitda=act["ebitda"], pat=act["pat"])
        rows.append(row)
    return rows


# ------------------------------------------------------------------ scoring
def ranks(xs):
    order = sorted(range(len(xs)), key=xs.__getitem__)
    out = [0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            out[order[k]] = (i + j) / 2
        i = j + 1
    return out


def corr(x, y):
    mx, my = mean(x), mean(y)
    sx, sy = sum((a - mx) ** 2 for a in x), sum((b - my) ** 2 for b in y)
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / math.sqrt(sx * sy) if sx and sy else 0


def by_date(rows):
    g = collections.defaultdict(list)
    for r in rows:
        g[r["day"]].append(r)
    return dict(sorted(g.items()))


def spread(xs):
    """Mean and t-statistic over dates. Stocks move together, so a date is one observation, not a hundred."""
    return mean(xs), (mean(xs) / (stdev(xs) / math.sqrt(len(xs))) if len(xs) > 2 and stdev(xs) else float("nan"))


def score(rows, drift=0.125):
    use = [r for r in rows if r.get("target") and r["after"]]
    out = dict(n=len(use), stocks=len({r["symbol"] for r in use}))
    names = dict(target=lambda r: r["target"], fair=lambda r: r["fair"], still=lambda r: r["still"],
                 naive=lambda r: r["price"] * (1 + drift), flat=lambda r: r["price"])
    err = lambda f, r: abs(math.log(r["after"] / max(f(r), r["price"] * .02)))
    out["error"] = {k: median(err(f, r) for r in use) for k, f in names.items()}
    dates = by_date(use)
    out["beat_naive"] = {d: (median(err(names["target"], r) for r in g), median(err(names["naive"], r) for r in g)) for d, g in dates.items()}
    ret = lambda r: r["after"] / r["price"] - 1
    out["ic"] = {k: {d: corr(ranks([f(r) / r["price"] for r in g]), ranks([ret(r) for r in g])) for d, g in dates.items()}
                 for k, f in names.items() if k in ("target", "fair", "still")}
    fifths = [[] for _ in range(5)]
    for g in dates.values():
        g = sorted(g, key=lambda r: r["target"] / r["price"])
        mid = mean(ret(r) for r in g)
        for q in range(5):
            part = g[len(g) * q // 5:len(g) * (q + 1) // 5]
            fifths[q].append((mean(ret(r) for r in part), mean(ret(r) for r in part) - mid, median(r["target"] / r["price"] - 1 for r in part)))
    out["fifths"] = [dict(predicted=mean(x[2] for x in f), ret=mean(x[0] for x in f), excess=spread([x[1] for x in f])) for f in fifths]
    out["top_less_bottom"] = [a[0] - b[0] for a, b in zip(fifths[4], fifths[0])]
    out["bias"] = median(r["target"] / r["price"] - 1 for r in use), median(ret(r) for r in use), mean(ret(r) for r in use)
    out["inside"] = dict(p80=mean(r["p10"] <= r["after"] <= r["p90"] for r in use), p50=mean(r["p25"] <= r["after"] <= r["p75"] for r in use),
                         below=mean(r["after"] < r["p10"] for r in use), above=mean(r["after"] > r["p90"] for r in use))
    out["loss"] = []
    for lo, hi in ((0, .2), (.2, .35), (.35, .5), (.5, .65), (.65, 1.01)):
        g = [r for r in use if lo <= r["loss"] < hi]
        if g:
            out["loss"].append((lo, min(hi, 1), len(g), mean(r["loss"] for r in g), mean(r["after"] < r["price"] for r in g)))
    out["dates"] = {d: (len(g), median(r["target"] / r["price"] - 1 for r in g), median(ret(r) for r in g)) for d, g in dates.items()}
    return out


def reach(rows, months):
    """How often the price got to the zone within so many months, against how often other stocks on that date moved as far."""
    out = []
    dates = by_date([r for r in rows if len(r.get("path", [])) >= months])
    peak = {d: [(max(r["path"][:months]) / r["price"] - 1, min(r["path"][:months]) / r["price"] - 1) for r in g] for d, g in dates.items()}
    for side in ("below", "above"):
        for name, _, _ in model.GAPS:
            hit, base, end, days = [], [], [], set()
            for d, g in dates.items():
                for r in g:
                    z = r.get("zone")
                    if not z or z["side"] != side or model.bucket(z["gap"]) != name:
                        continue
                    up, down = max(r["path"][:months]) / r["price"] - 1, min(r["path"][:months]) / r["price"] - 1
                    hit.append(up >= z["gap"] if side == "below" else down <= z["gap"])
                    base.append(mean((u >= z["gap"]) if side == "below" else (w <= z["gap"]) for u, w in peak[d]))
                    end.append(r["path"][months - 1] / r["price"] - 1 - mean(x["path"][months - 1] / x["price"] - 1 for x in g))
                    days.add(d)
            if hit:
                out.append(dict(side=side, gap=name, months=months, n=len(hit), dates=len(days), reached=mean(hit), any_stock=mean(base), excess=mean(end)))
    return out


def zone_skill(rows, months):
    """Rank correlation, by date, between the distance to the zone and the return that followed."""
    out = {}
    for d, g in by_date([r for r in rows if r.get("zone") and len(r.get("path", [])) >= months]).items():
        out[d] = corr(ranks([r["zone"]["mid"] / r["price"] for r in g]), ranks([r["path"][months - 1] / r["price"] for r in g]))
    return out


def keep_measured(rows):
    """How much of the gap to the usual multiple is still there a year on, from the stocks themselves."""
    at = {(r["symbol"], r["day"]): r for r in rows if not r["quarters"]}
    out = {}
    for key in ("pe", "ev"):
        pairs = collections.defaultdict(list)
        for (s, day), r in at.items():
            n = at.get((s, f"{int(day[:4])+1}{day[4:]}"))
            if n and r.get("legs", {}).get(key) and n["today"].get(key):
                now, usual = r["legs"][key]
                pairs[day].append((math.log(now / usual), math.log(n["today"][key] / usual)))
        allp = [p for v in pairs.values() for p in v]
        fit = lambda ps: sum(a * b for a, b in ps) / sum(a * a for a, _ in ps)
        if len(allp) > 50:
            lim = [(a, max(-2, min(2, b))) for a, b in allp if abs(a) < 2]
            k = fit(lim)
            out[key] = dict(keep=k, by_date={d: fit([(a, max(-2, min(2, b))) for a, b in v if abs(a) < 2]) for d, v in sorted(pairs.items())},
                            sigma=stdev([b - k * a for a, b in lim]), n=len(lim))
    return out


def forecast_error(rows):
    use = [r for r in rows if r.get("act") and not r["quarters"] and r["day"].endswith("06-30")]
    out = {}
    for k in ("rev", "ebitda", "pat"):
        xs = [r["act"][k] / r["fc"][k] - 1 for r in use if r["fc"][k] > 0]
        out[k] = dict(n=len(xs), bias=median(xs), size=median(abs(x) for x in xs))
    return out


def run(size, workers=4):
    recs = load(size)
    lender = [r for r in recs if r.get("company", {}).get("kind") == "lender" or r["now"] in INSURERS]
    lost = [r for r in recs if r not in lender and "months" not in r]
    good = [r for r in recs if r not in lender and "months" in r]
    with ProcessPoolExecutor(workers) as ex:
        rows = [x for part in ex.map(test_one, good, chunksize=4) for x in part]
    compared, bad = price_check(good)            # a price that is not NSE's makes every past multiple wrong
    off = {(s, y) for s, y, _ in bad}
    every = rows
    rows = [r for r in rows if (r["symbol"], int(r["day"][:4])) not in off]
    return dict(every=every, compared=compared, off=bad, listed=len(recs), lenders=len(lender), lost=[(r["symbol"], r.get("error")) for r in lost], tested=len(good), rows=rows)


def price_check(recs):
    """Yahoo's adjusted closes, with the splits put back, against NSE's own closes each June. Returns (compared, off by over 5%)."""
    n, bad = 0, []
    for y in YEARS:
        got = nse.last_trading(dt.date(y, 6, 30))
        if not got:
            continue
        for r in recs:
            raw = got[1].get(r["symbol"]) or got[1].get(r["now"])
            adj = dict(r["months"]).get(f"{y}-06-30")
            if raw and adj:
                n += 1
                back = adj * math.prod(k for day, k in r["events"] if day > f"{y}-06-30")
                if abs(back / raw - 1) > .05:
                    bad.append((r["symbol"], y, round(back / raw, 2)))
    return n, bad


# ------------------------------------------------------------------ report
def zone_report(main):
    o = ["## Do prices return to the mean/median zone?", "",
         "Reached: a month-end close got to the near edge of the zone as it stood on the first day. Any stock: how often all stocks on the same dates "
         "moved that far, whatever their own zone. Only the difference is due to the zone.", "",
         "| Price was | Gap to zone | Within | Cases | Reached | Any stock | Difference | Return against all stocks |", "|---|---|---|---|---|---|---|---|"]
    table = [x for m in (12, 24, 36) for x in reach(main, m)]
    order = [g[0] for g in model.GAPS]
    for x in sorted(table, key=lambda x: (x["side"] != "below", order.index(x["gap"]), x["months"])):
        o.append(f"| {x['side']} | {x['gap']} | {x['months'] // 12} year{'s' if x['months'] > 12 else ''} | {x['n']} | {x['reached']:.0%} | {x['any_stock']:.0%} | "
                 f"{100 * (x['reached'] - x['any_stock']):+.0f} pts | {x['excess']:+.0%} |")
    o += ["", "| Ranking by distance to the zone | Average rank correlation | Dates | By date |", "|---|---|---|---|"]
    for m in (12, 24, 36):
        v = zone_skill(main, m)
        o.append(f"| {m // 12} year{'s' if m > 12 else ''} on | {mean(v.values()):+.3f} | {len(v)} | {', '.join(f'{x:+.2f}' for x in v.values())} |")
    return o


def write(res, folder="out"):
    main = [r for r in res["rows"] if r["day"].endswith("06-30")]
    s, k, f = score(main), keep_measured(main), forecast_error(main)
    p = lambda x: f"{x:+.0%}"
    q = lambda x: f"{x:.0%}"
    o = [f"# Back-test, run {dt.date.today()}", "",
         f"{s['n']} valuations of {s['stocks']} stocks, on 30 June of {YEARS[0]} to {YEARS[-1]}, each checked a year later. Prices only, no dividends.", "",
         *zone_report(main), "",
         "## Typical error (median, log points; lower is better)", "", "| Guess for the price in a year | Error |", "|---|---|"]
    lab = dict(target="The target", fair="Fair value", still="Earnings grow, multiple stays as it is", naive="Today's price + 12.5%", flat="Today's price")
    o += [f"| {lab[a]} | {b:.3f} |" for a, b in sorted(s["error"].items(), key=lambda x: x[1])]
    o += ["", "## Year by year", "", "| From | Stocks | Median return predicted | Median return | Target's error | Price + 12.5%'s error | Rank correlation |", "|---|---|---|---|---|---|---|"]
    for d, (n, a, b) in s["dates"].items():
        e = s["beat_naive"][d]
        o.append(f"| {d} | {n} | {p(a)} | {p(b)} | {e[0]:.3f} | {e[1]:.3f} | {s['ic']['target'][d]:+.2f} |")
    o += ["", "## Does it rank stocks?", "", "| Order by | Average rank correlation | t over dates | 90% range |", "|---|---|---|---|"]
    for a, b in s["ic"].items():
        m, t = spread(list(b.values()))
        se = abs(m / t) if t else stdev(b.values()) / math.sqrt(len(b))
        o.append(f"| {lab[a]} | {m:+.3f} | {t:+.1f} | {m - 1.9 * se:+.2f} to {m + 1.9 * se:+.2f} |")
    o += ["", "| Fifth, by predicted return | Predicted (median) | Average return | Against all stocks that year | t |", "|---|---|---|---|---|"]
    for i, x in enumerate(s["fifths"]):
        o.append(f"| {['Lowest','2','3','4','Highest'][i]} | {p(x['predicted'])} | {p(x['ret'])} | {p(x['excess'][0])} | {x['excess'][1]:+.1f} |")
    m, t = spread(s["top_less_bottom"])
    o += ["", f"Highest less lowest fifth: {p(m)} a year (t {t:+.1f}); by year {', '.join(p(x) for x in s['top_less_bottom'])}."]
    i = s["inside"]
    o += ["", "## Are the ranges honest?", "", "| | Promised | Happened |", "|---|---|---|", f"| Inside bad year to good year | 80% | {q(i['p80'])} |",
          f"| Inside the middle half | 50% | {q(i['p50'])} |", f"| Below the bad year | 10% | {q(i['below'])} |", f"| Above the good year | 10% | {q(i['above'])} |",
          "", "| Chance of loss it gave | Cases | Average given | Fell |", "|---|---|---|---|"]
    o += [f"| {q(a)} to {q(b)} | {n} | {q(x)} | {q(y)} |" for a, b, n, x, y in s["loss"]]
    o += ["", "## How much of the gap to the usual multiple remains after a year", "", "The engine assumes 67%.", "", "| Route | Measured | Range over dates | Pairs |", "|---|---|---|---|"]
    for a, b in k.items():
        v = list(b["by_date"].values())
        o.append(f"| {'P/E' if a == 'pe' else 'EV/EBITDA'} | {q(b['keep'])} | {q(min(v))} to {q(max(v))} | {b['n']} |")
    o += ["", "## This-year forecast, made with no quarter reported and no guidance", "", "| | Typical miss | Actual less forecast (median) |", "|---|---|---|"]
    o += [f"| {n} | {q(f[a]['size'])} | {p(f[a]['bias'])} |" for a, n in (("rev", "Revenue"), ("ebitda", "EBITDA"), ("pat", "Profit"))]
    nov = [r for r in res["rows"] if r["day"].endswith("11-30") and r.get("target") and r["after"]]
    both = {r["symbol"] for r in nov if r["quarters"]} & {r["symbol"] for r in nov if not r["quarters"]}
    if len(both) > 20:
        e = {z: median(abs(math.log(r["after"] / max(r["target"], .02 * r["price"]))) for r in nov if r["symbol"] in both and r["quarters"] == z) for z in (True, False)}
        ic = {z: (lambda g: corr(ranks([r["target"] / r["price"] for r in g]), ranks([r["after"] / r["price"] for r in g])))(
            [r for r in nov if r["symbol"] in both and r["quarters"] == z]) for z in (True, False)}
        o += ["", "## Do the reported quarters help?", "", f"One date only, 30 November 2025, {len(both)} stocks.", "", "| | Error | Rank correlation |", "|---|---|---|",
              f"| With two quarters | {e[True]:.3f} | {ic[True]:+.2f} |", f"| Without | {e[False]:.3f} | {ic[False]:+.2f} |"]
    o += ["", "## Coverage", "", f"{res['listed']} most traded NSE shares of late June 2018: {res['lenders']} lenders and insurers are out of scope, "
          f"{len(res['lost'])} have no usable data today, {res['tested']} were run.", "", "No data: " + (", ".join(a for a, _ in res["lost"]) or "none") + "."]
    z = score([r for r in res["every"] if r["day"].endswith("06-30")])
    o += ["", f"Prices were compared with NSE's own files {res['compared']} times. {len(res['off'])} were off by over 5%, mostly demergers and rights issues, "
          f"and those stock-years are left out. With them in, the target's error is {z['error']['target']:.3f} and its rank correlation "
          f"{mean(z['ic']['target'].values()):+.3f}."]
    out = pathlib.Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    (out / "BACKTEST.md").write_text("\n".join(o) + "\n")
    (out / "odds.json").write_text(json.dumps([{k: round(v, 5) if isinstance(v, float) else v for k, v in x.items()} for m in (12, 24, 36) for x in reach(main, m)], indent=0))
    (out / "backtest-rows.json").write_text(json.dumps(res["rows"]))
    return out / "BACKTEST.md"


def main(size, do_collect, folder):
    if do_collect:
        return collect(size)
    res = run(size)
    path = write(res, folder)
    print(path.read_text())
