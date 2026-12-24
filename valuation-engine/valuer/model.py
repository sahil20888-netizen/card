"""The arithmetic. Pure functions: a company dict in, a result dict out.

Money is Rs crore, shares are crore, per-share figures are rupees, rates are fractions.
Where a constant is a judgement and not something read from data, it is in RULES.
"""
import datetime as dt
import json
import math
import pathlib
import random
from statistics import median, pstdev

RULES = dict(
    rf=0.054, erp=0.071,      # rf: ten-year yield less India's sovereign default spread, to pair with this premium
    terminal_growth=None,   # None: the risk-free rate
    cash_yield=0.0725,       # other income above this share of treasury is treated as operating
    statutory_tax=0.2517, tax_fade_years=4,
    growth_fade_years=5, margin_fade=0.68,
    growth_cap=(-0.10, 0.35),
    keep_prior=0.67,         # share of the gap to the usual multiple still there a year later
    sigma_prior_years=8,
    sigma_multiple=0.42, sigma_earnings=0.25,
    min_months=24, full_months=48, own_cap_with_peers=0.75, min_peers=6,
    pe_max=100, ev_max=60, runs=10000, debt_cost=0.09,
    reinvest=0.5,            # capital for a new rupee of sales, as a share of the average rupee's
)


class CannotValue(Exception):
    pass


def d(s):
    return dt.date.fromisoformat(s) if isinstance(s, str) else s


def fy_of(day):
    """Indian fiscal year: FY27 is April 2026 to March 2027."""
    return day.year + (day.month > 3)


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def quantile(xs, q):
    xs = sorted(xs)
    i = (len(xs) - 1) * q
    lo = math.floor(i)
    hi = math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def ebit(a):
    return a["ebitda"] - a.get("depreciation", 0)


# ---------------------------------------------------------------- cost of capital
def cost_of_capital(c, R):
    beta = c.get("beta", 1.0)
    ke = R["rf"] + beta * R["erp"]
    debt, cap = c["balance"].get("debt", 0), c["price"] * c["shares"]
    kd = R["debt_cost"] * (1 - R["statutory_tax"])
    return dict(beta=beta, rf=R["rf"], erp=R["erp"], ke=ke,
                wacc=(ke * cap + min(kd, ke) * debt) / (cap + debt))


# ---------------------------------------------------------------- guidance
def guidance_path(c, last):
    """Turn firm, company-wide, dated statements into {fy: growth}, {fy: EBITDA margin}."""
    growth, margin, used = {}, {}, []
    rev, ebd = last["revenue"], last["ebitda"]
    items = [g for g in c.get("reading", {}).get("guidance", [])
             if g.get("firm") and g.get("company_wide") and g.get("fy")
             and g.get("value") is not None and not g.get("rejected")]
    revenue_at = {}
    for g in sorted(items, key=lambda g: g["fy"]):
        n = g["fy"] - last["fy"]
        if n < 1:
            continue
        v = sum(g["value"]) / 2 if isinstance(g["value"], list) else g["value"]
        if g["metric"] == "revenue":
            rate = (v / rev) ** (1 / n) - 1
            revenue_at[g["fy"]] = v
            for k in range(1, n + 1):
                growth.setdefault(last["fy"] + k, rate)
        elif g["metric"] == "revenue_growth":
            growth.setdefault(g["fy"], v)
        elif g["metric"] not in ("ebitda", "ebitda_margin"):
            continue
        used.append(g)
    m0 = ebd / rev
    for g in sorted(items, key=lambda g: g["fy"]):
        n = g["fy"] - last["fy"]
        if n < 1 or g["metric"] not in ("ebitda", "ebitda_margin"):
            continue
        v = sum(g["value"]) / 2 if isinstance(g["value"], list) else g["value"]
        if g["metric"] == "ebitda":
            if g["fy"] not in revenue_at:
                used.remove(g)          # an amount with no revenue beside it gives no margin
                continue
            v = v / revenue_at[g["fy"]]
        for k in range(1, n + 1):       # straight line from last year's margin
            margin.setdefault(last["fy"] + k, m0 + (v - m0) * k / n)
    return growth, margin, used


# ---------------------------------------------------------------- this year
def this_year(c, last, growth_guide, margin_guide):
    fy = last["fy"] + 1
    q = {(fy_of(d(x["end"])), d(x["end"]).month): x for x in c.get("quarters", [])}
    done = [(m, q[(fy, m)]) for m in (6, 9, 12, 3) if (fy, m) in q]
    prev = [q.get((fy - 1, m)) for m, _ in done]
    n = len(done)
    out = dict(fy=fy, quarters_reported=n)
    hist = c["annual"]
    gs = [b["revenue"] / a["revenue"] - 1 for a, b in zip(hist, hist[1:]) if a["revenue"] > 0]
    es = [b["ebitda"] / a["ebitda"] - 1 for a, b in zip(hist, hist[1:]) if a["ebitda"] > 0 and b["ebitda"] > 0]
    own = trajectory(hist)
    if n and all(prev):
        rnow, rprev = (sum(x["revenue"] for x in s) for s in ([x for _, x in done], prev))
        enow, eprev = (sum(x["ebitda"] for x in s) for s in ([x for _, x in done], prev))
        out.update(ytd_growth=rnow / rprev - 1, ytd_margin=enow / rnow, ytd_margin_prev=eprev / rprev)
        rq = last["revenue"] * rnow / rprev
        # last year scaled by the growth so far; where profit was thin or negative, use the margin so far
        eq = last["ebitda"] * enow / eprev if eprev > 0.02 * rprev and last["ebitda"] > 0 else rq * enow / rnow
        if n == 4:
            rq, eq = rnow, enow
    else:
        rq = last["revenue"] * (1 + own)
        eq = rq * last["ebitda"] / last["revenue"]
        n = 0
    left = 1 - n / 4
    band = lambda xs, dflt: clip(1.28 * left * (pstdev(xs[-5:]) if len(xs) > 2 else dflt), 0, 0.6)
    br, be = band(gs, 0.15), band(es, 0.3)
    out.update(rev_quarters=rq, rev_range=(rq * (1 - br), rq * (1 + br)),
               ebitda_quarters=eq, ebitda_range=(eq - abs(eq) * be, eq + abs(eq) * be))
    w = (n + 1) / 5                     # weight on the reported quarters; the rest goes to guidance
    rev, e = rq, eq
    if fy in growth_guide:
        out["rev_guided"] = last["revenue"] * (1 + growth_guide[fy])
        rev = w * rq + (1 - w) * out["rev_guided"]
    if fy in margin_guide:
        out["ebitda_guided"] = out.get("rev_guided", rev) * margin_guide[fy]
        e = w * eq + (1 - w) * out["ebitda_guided"]
    out.update(revenue=rev, ebitda=e, growth=rev / last["revenue"] - 1)
    return out


def trajectory(hist):
    """Growth the record supports: the median of the last five years, capped."""
    gs = [b["revenue"] / a["revenue"] - 1 for a, b in zip(hist, hist[1:]) if a["revenue"] > 0][-5:]
    return clip(median(gs), *RULES["growth_cap"]) if gs else 0.10


def long_run_margin(hist):
    """EBIT margin a business settles at: midway between its long-run median and last year."""
    ms = [ebit(a) / a["revenue"] for a in hist if a["revenue"] > 0]
    return (median(ms) + ms[-1]) / 2, median(ms)


# ---------------------------------------------------------------- forward path
def forward(c, R, ty, growth_guide, margin_guide):
    hist, last = c["annual"], c["annual"][-1]
    g_end = R["terminal_growth"] if R["terminal_growth"] is not None else R["rf"]
    lr_target, lr_median = long_run_margin(hist)
    dep_share = last.get("depreciation", 0) / last["revenue"]
    now = [x for x in c.get("quarters", []) if fy_of(d(x["end"])) == ty["fy"]]

    def run_rate(key):
        xs = [x[key] for x in now if x.get(key) is not None]
        return sum(xs) * 4 / len(xs) if xs else last.get(key, 0)
    dep, oi, fin = run_rate("depreciation"), run_rate("other_income"), run_rate("interest")
    if c.get("tax_rate") is not None:
        t0 = c["tax_rate"]
    else:
        pb, tx = last.get("pbt", 0), last.get("tax", 0)
        t0 = clip(tx / pb, 0.10, 0.35) if pb > 0 else R["statutory_tax"]
    kept = 1 - c.get("minority_share", 0)   # share of profit belonging to the listed company's holders
    rows, rev = [], last["revenue"]
    fade_from = max(growth_guide) if growth_guide else ty["fy"]
    g = None
    for i in range(10):
        fy = ty["fy"] + i
        if i == 0:
            growth, basis = ty["growth"], "reported quarters + the rest"
            rev = ty["revenue"]
            m = (ty["ebitda"] - dep) / rev
        else:
            if fy in growth_guide:
                growth, basis = growth_guide[fy], "management's growth"
            else:
                if g is None:            # the fade starts from the last guided or supported growth
                    if growth_guide and fade_from > ty["fy"]:
                        start, first = growth_guide[fade_from], fade_from
                    else:
                        start = clip((ty["growth"] + trajectory(hist)) / 2, *R["growth_cap"])
                        first = ty["fy"] + 1
                    g = (start, first)
                k = clip((fy - g[1]) / R["growth_fade_years"], 0, 1)
                growth, basis = g[0] + (g_end - g[0]) * k, "growth fading to the long run"
            rev *= 1 + growth
            if fy in margin_guide:
                m = margin_guide[fy] - dep_share
            else:
                m = lr_target + (m - lr_target) * R["margin_fade"]
        e = m * rev
        pbt = e + oi - fin
        t = t0 + (R["statutory_tax"] - t0) * min(1, i / R["tax_fade_years"])
        pat = pbt * (1 - t) if pbt > 0 else pbt
        rows.append(dict(fy=fy, revenue=rev, growth=growth, ebit_margin=m, ebitda=e + dep, depreciation=dep,
                         ebit=e, other_income=oi, interest=fin, pbt=pbt, tax_rate=t, pat=pat,
                         eps=pat * kept / c["shares"], basis=basis))
    return rows, dict(long_run_margin=lr_target, median_margin=lr_median, terminal_growth=g_end, kept=kept)


# ---------------------------------------------------------------- multiples
def treasury(c):
    b = c["balance"]
    return b.get("cash", 0) + b.get("lt_deposits", 0)


def cash_eps(c, R, other_income, tax, cash, shares, kept=1):
    """The part of EPS that is interest on the cash, taken out before a multiple is applied."""
    return min(max(other_income, 0), R["cash_yield"] * cash) * (1 - tax) * kept / shares


def usual_multiple(series, given=None):
    """Quartiles of the monthly record, or a range handed in."""
    if given:
        return dict(low=given["low"], mid=given["mid"], high=given["high"], mean=given.get("mean", given["mid"]), n=given.get("months", 48),
                    since=given.get("since"), keep=given.get("keep"), sigma=given.get("sigma"))
    xs = [v for _, v in series]
    if len(xs) < 6:
        return None
    lo, hi = quantile(xs, .05), quantile(xs, .95)       # extremes are pulled in before the mean is taken
    out = dict(low=quantile(xs, .25), mid=median(xs), high=quantile(xs, .75), n=len(xs),
               mean=sum(clip(x, lo, hi) for x in xs) / len(xs), since=series[0][0],
               keep=None, sigma=None)
    logs = [math.log(v / out["mid"]) for v in xs]
    pairs = [(a, b) for a, b in zip(logs, logs[12:])]
    if len(pairs) >= 12:                # overlapping pairs: one independent reading a year, so lean on the prior
        n, own = len(pairs) / 12, pstdev([y - RULES["keep_prior"] * x for x, y in pairs])
        out["sigma"] = clip((own * n + RULES["sigma_multiple"] * RULES["sigma_prior_years"]) / (n + RULES["sigma_prior_years"]), 0.15, 0.6)
    return out


def peer_multiple(c, R, key):
    """The six closest passing peers, weighted median, at the company's usual premium to them."""
    top = R["pe_max"] if key == "pe" else R["ev_max"]
    me = c.get("ratios") or {}
    ok = []
    for p in c.get("peers", []):
        v = p.get(key)
        if p.get("drop") or v is None or not 0 < v <= top:
            continue
        gap = 0
        for f, scale in dict(roe=.10, margin=.10, debt_equity=.5, log_mcap=1.5, growth=.15).items():
            a, b = me.get(f), p.get(f)
            gap += min(abs(a - b) / scale, 3) if a is not None and b is not None else 1.5
        ok.append((not p.get("keep"), gap, p))
    ok.sort(key=lambda x: x[:2])
    out = dict(passed=len(ok), counted=len(ok) >= R["min_peers"])
    use = [(p[key], p.get("weight", 1)) for _, _, p in ok[:R["min_peers"]]]
    if use:
        use.sort()
        half, run = sum(w for _, w in use) / 2, 0
        for i, (v, w) in enumerate(use):
            run += w
            if abs(run - half) < 1e-9 and i + 1 < len(use):
                v = (v + use[i + 1][0]) / 2
            if run >= half - 1e-9:
                out["median"] = v
                break
        prem = (c.get("premium") or {}).get(key)
        out["premium"] = clip(prem, .5, 2) if prem else 1.0
        out["mid"] = out["median"] * out["premium"]
        out["used"] = [p["symbol"] for _, _, p in ok[:R["min_peers"]]]
    return out


# ---------------------------------------------------------------- the whole valuation
def value(c, rules=None):
    R = {**RULES, **c.get("rules", {}), **(rules or {})}
    if c.get("kind") in ("lender", "insurer"):
        raise CannotValue("Banks, lenders and insurers need a book-value model; this engine prices operating companies.")
    c = {**c, "annual": sorted(c["annual"], key=lambda a: a["fy"])}
    if c.get("break_fy"):
        full = [a for a in c["annual"] if a["fy"] >= c["break_fy"]]
    else:
        full = c["annual"]
    last, day = c["annual"][-1], d(c["valued_on"])
    ahead = fy_of(day) - last["fy"]
    if ahead != 1 and not (ahead == 2 and day.month in (4, 5, 6)):   # April-June: results may still be pending
        raise CannotValue(f"Latest annual figures are FY{last['fy'] % 100}; {day} needs FY{(fy_of(day) - 1) % 100}.")
    broker = c.get("kind") == "broker"
    if broker and not c["balance"].get("reviewed"):     # most of a broker's cash belongs to its clients
        c["balance"] = {**c["balance"], "cash": 0, "lt_deposits": 0}
    P, N, b = c["price"], c["shares"], c["balance"]
    k = cost_of_capital(c, R)
    gg, mg, used = guidance_path(c, last)
    ty = this_year(c, last, gg, mg)
    fwd, lr = forward(c, R, ty, gg, mg)
    y0, y1 = fwd[0], fwd[1]
    kept = lr["kept"]
    w = clip(1 - (dt.date(ty["fy"], 3, 31) - day).days / 365, 0, 1)
    mix = lambda key: y0[key] * (1 - w) + y1[key] * w
    cash, cps = treasury(c), treasury(c) / N
    minority = b.get("minority", 0)
    bridge = b.get("cash", 0) - b.get("debt", 0)      # long-term deposits stay inside EV multiples
    res = dict(company=c, rules=R, capital=k, this_year=ty, forward=fwd, long_run=lr, guidance_used=used,
               ntm_weight=w, guided_growth=gg, guided_margin=mg, checks=[], withheld=None)

    eps_x = y0["eps"] - cash_eps(c, R, y0["other_income"], y0["tax_rate"], cash, N, kept)
    ntm_cash_eps = cash_eps(c, R, mix("other_income"), mix("tax_rate"), cash, N, kept)
    eps_n = mix("eps") - ntm_cash_eps
    ebd_n = mix("ebitda")
    ev = P * N - bridge + minority
    today = dict(pe=(P - cps) / eps_x if eps_x > 0 and P > cps else None,
                 ev=ev / y0["ebitda"] if y0["ebitda"] > 0 and ev > 0 else None)
    given = c.get("own_range") or {}
    hist = c.get("multiple_history") or {}
    routes, own_all, peers_all = {}, {}, {}
    for key, base in (("pe", eps_x), ("ev", y0["ebitda"])):
        own = usual_multiple([(m, v) for m, v in hist.get(key, [])], given.get(key))
        peers = peer_multiple(c, R, "pe" if key == "pe" else "ev_ebitda")
        own_all[key], peers_all[key] = own, peers
        if base <= 0 or (broker and key == "ev"):       # and its borrowing funds client loans, so EV means little
            continue
        n = own["n"] if own else 0
        if peers["counted"]:
            wo = min(R["own_cap_with_peers"], n / R["full_months"])
        elif n >= R["min_months"]:
            wo = 1.0
        else:
            continue
        wo = c.get("own_weight", wo) if peers["counted"] and own else wo
        price = (lambda m: m * eps_x + cps) if key == "pe" else (lambda m: (m * y0["ebitda"] + bridge - minority) / N)
        # Peers are quoted on trailing profit with the cash in, so that is how they are applied.
        t_pe = c.get("trailing", {}).get("eps") or last["pat"] * kept / N
        t_ev = c.get("trailing", {}).get("ebitda") or last["ebitda"]
        pp = None
        if peers["counted"]:
            pp = peers["mid"] * t_pe if key == "pe" else (peers["mid"] * t_ev + bridge - minority) / N
        po = price(own["mid"]) if own and wo > 0 else None
        val = wo * po + (1 - wo) * pp if po is not None and pp is not None else (po if pp is None else pp)
        implied = (val - cps) / eps_x if key == "pe" else (val * N - bridge + minority) / y0["ebitda"]
        if val > 0 and implied > 0:
            routes[key] = dict(value=val, own=po, peers=pp, own_weight=wo if own else 0, usual=implied)
    res.update(today=today, own=own_all, peers=peers_all, routes=routes, eps_ex_cash=eps_x, cash_per_share=cps,
               bridge=bridge, minority=minority, eps_ntm=mix("eps"), eps_ntm_ex=eps_n, ebitda_ntm=ebd_n)
    res["zone"] = reversion_zone(c, R, res, y0["ebitda"])
    core_tax = R["statutory_tax"]
    ep = last["revenue"] * lr["long_run_margin"] * (1 - core_tax)
    res["earnings_power"] = (ep / k["wacc"] + cash - b.get("debt", 0) - minority) / N if ep > 0 else None

    if not routes:
        res["withheld"] = "No usable multiple: too little own history and fewer than six passing peers, or no profit to price."
    elif c.get("break_fy") and not full:
        res["withheld"] = (f"The business changed in FY{(c['break_fy']-1)%100} and no full year after it has been "
                           "reported, so there is nothing comparable to price.")
    if res["withheld"]:
        res["zone"] = None
    if not res["withheld"]:
        vals = [r["value"] for r in routes.values()]
        res["fair_value"], res["fair_low"], res["fair_high"] = sum(vals) / len(vals), min(vals), max(vals)
        res["target"] = one_year(c, R, res, k)
    res["priced_in"] = priced_in(c, R, res, k)
    res["quality"] = quality(c["annual"] if not c.get("break_fy") else (full or c["annual"]))
    res["shareholding"] = shareholding(c.get("shareholding", []))
    res["track_record"] = track_record(c.get("reading", {}).get("promises", []))
    aspirations(c, R, res)
    sanity(res)
    return res


def reversion_zone(c, R, res, ebitda):
    """The main reading: today's prices at which the stock's multiples stand at their own mean and median.

    Own record only, on this year's earnings. The zone runs from the lowest to the highest of the four prices
    (P/E and EV/EBITDA, each at its mean and its median). None if fewer than 24 months are on record.
    """
    points = {}
    for key, base in (("pe", res["eps_ex_cash"]), ("ev", ebitda)):
        own = res["own"][key]
        if not own or own["n"] < R["min_months"] or base <= 0 or (key == "ev" and c.get("kind") == "broker"):
            continue
        for stat, m in (("mean", own["mean"]), ("median", own["mid"])):
            p = m * base + res["cash_per_share"] if key == "pe" else (m * base + res["bridge"] - res["minority"]) / c["shares"]
            if p > 0:
                points[f"{key}_{stat}"] = p
    if not points:
        return None
    lo, hi, P = min(points.values()), max(points.values()), c["price"]
    side = "below" if P < lo else "above" if P > hi else "inside"
    gap = lo / P - 1 if side == "below" else hi / P - 1 if side == "above" else 0.0
    return dict(low=lo, high=hi, mid=(lo + hi) / 2, points=points, side=side, gap=gap)


def bucket(gap):
    """Which row of the back-test's table a gap belongs to."""
    for name, lo, hi in GAPS:
        if lo <= abs(gap) < hi:
            return name
    return None


def odds(zone):
    """What the back-test found for stocks this far from their zone: [{months, reached, any_stock, n}]."""
    if not zone or zone["side"] == "inside":
        return []
    f = pathlib.Path(__file__).with_name("odds.json")
    return [x for x in json.loads(f.read_text()) if x["side"] == zone["side"] and x["gap"] == bucket(zone["gap"])] if f.exists() else []


GAPS = [("under 10%", 0, .10), ("10% to 25%", .10, .25), ("25% to 50%", .25, .50), ("over 50%", .50, 99)]


def one_year(c, R, res, k):
    N, P = c["shares"], c["price"]
    legs = {}
    for key, r in res["routes"].items():
        own, now = res["own"][key], res["today"][key]
        base = res["eps_ntm_ex"] if key == "pe" else res["ebitda_ntm"]
        if now is None or base <= 0:
            continue
        keep = (own or {}).get("keep") or R["keep_prior"]
        legs[key] = dict(base=base, now=now, usual=r["usual"], keep=keep,
                         exit=r["usual"] * (now / r["usual"]) ** keep,
                         sigma=(own or {}).get("sigma") or R["sigma_multiple"])
    if not legs:
        return None

    def price(key, base, mult):
        if key == "pe":
            return base * mult + res["cash_per_share"]
        return (base * mult + res["bridge"] - res["minority"]) / N
    for key, l in legs.items():
        l["value"] = price(key, l["base"], l["exit"])
        l["full"] = price(key, l["base"], l["usual"])
    rng = random.Random(7)
    runs = []
    for _ in range(R["runs"]):
        ze, zm = rng.gauss(0, 1), rng.gauss(0, 1)
        shock = R["sigma_earnings"] * ze
        runs.append(sum(max(0, price(key, l["base"], l["exit"] * math.exp(shock + l["sigma"] * zm)))
                        for key, l in legs.items()) / len(legs))
    runs.sort()
    mid = sum(l["value"] for l in legs.values()) / len(legs)
    dps = c.get("dps", 0)
    t = dict(price=mid, legs=legs, dps=dps, ret=(mid + dps) / P - 1, p10=quantile(runs, .1), p25=quantile(runs, .25),
             p75=quantile(runs, .75), p90=quantile(runs, .9), loss=sum(x + dps < P for x in runs) / len(runs),
             full_reversion=sum(l["full"] for l in legs.values()) / len(legs), hurdle=k["ke"],
             needed=P * (1 + k["ke"]) - dps)
    t["pay_up_to"] = [(r, (mid + dps) / (1 + r)) for r in sorted({.08, .10, .12, k["ke"], .15})]
    # Sensitivity: margin over the next twelve months against the exit multiple
    rev = res["forward"][0]["revenue"] * (1 - res["ntm_weight"]) + res["forward"][1]["revenue"] * res["ntm_weight"]
    tax = res["forward"][1]["tax_rate"]
    kept = res["long_run"]["kept"]
    m0 = (res["ebitda_ntm"] - res["forward"][0]["depreciation"]) / rev

    def at(m, scale):
        s = 0
        for key, l in legs.items():
            de = (m - m0) * rev
            base = l["base"] + (de * (1 - tax) * kept / N if key == "pe" else de)
            s += price(key, max(base, 0), l["exit"] * scale)
        return s / len(legs)
    lead = "pe" if "pe" in legs else "ev"
    own = res["own"][lead] or {}
    cols = [legs[lead]["exit"], own.get("low"), own.get("mid"), own.get("high")]
    cols = sorted({round(x, 1) for x in cols if x})
    rows = [m0 + x for x in (-.02, -.01, 0, .01, .02)]
    t["grid"] = dict(lead=lead, margin=m0, cols=cols, rows=[(m, [at(m, x / legs[lead]["exit"]) for x in cols]) for m in rows],
                     per_point=at(m0 + .01, 1) - at(m0, 1))
    need = []
    for r in sorted({k["ke"], .15, .20}):
        goal = P * (1 + r) - dps
        need.append(dict(ret=r, price=goal, margin=bisect(lambda m: at(m, 1) - goal, -.5, .9),
                         multiple=(lambda s: s and s * legs[lead]["exit"])(bisect(lambda s: at(m0, s) - goal, .01, 20))))
    t["bring"] = need
    return t


def bisect(f, lo, hi):
    a, b = f(lo), f(hi)
    if a * b > 0:
        return None
    for _ in range(80):
        m = (lo + hi) / 2
        if (f(m) > 0) == (b > 0):
            hi = m
        else:
            lo = m
    return (lo + hi) / 2


def priced_in(c, R, res, k):
    """What a ten-year cash-flow model must assume to give today's price."""
    last, fwd, gt = c["annual"][-1], res["forward"], res["long_run"]["terminal_growth"]
    cap = last.get("equity", 0) + last.get("borrowings", 0) - treasury(c)
    s2c = clip(R["reinvest"] * cap / last["revenue"], 0.05, 1.0) if last.get("equity") else 0.35
    r = k["wacc"]
    if r <= gt + .01:
        return None

    def worth(growth, margins):
        rev, pv = last["revenue"], 0
        for i in range(10):
            new = rev * (1 + (growth if growth is not None else fwd[i]["growth"]))
            fcf = new * margins[i] * (1 - R["statutory_tax"]) - s2c * (new - rev)
            pv += fcf / (1 + r) ** (i + .5)
            rev = new
        tv = rev * (1 + gt) * margins[-1] * (1 - R["statutory_tax"]) - s2c * rev * gt
        pv += tv / (r - gt) / (1 + r) ** 9.5
        return (pv + treasury(c) - c["balance"].get("debt", 0) - res["minority"]) / c["shares"]
    path = [f["ebit_margin"] for f in fwd]
    ml = ebit(last) / last["revenue"]
    ms = {a["fy"]: ebit(a) / a["revenue"] for a in c["annual"] if a["revenue"] > 0}
    best = max(ms, key=ms.get)
    n = min(10, len(c["annual"]) - 1)
    first = c["annual"][-1 - n]
    own = (last["revenue"] / first["revenue"]) ** (1 / n) - 1 if n and first["revenue"] > 0 else None
    # Search only up to the peak: past it, faster growth stops adding value.
    def solve_growth(margins):
        grid = [x / 100 for x in range(-20, 81)]
        for a, b in zip(grid, grid[1:]):
            fa, fb = worth(a, margins) - c["price"], worth(b, margins) - c["price"]
            if fa <= 0 <= fb:
                return bisect(lambda g: worth(g, margins) - c["price"], a, b)
        return None
    return dict(growth=solve_growth(path), growth_last_margin=solve_growth([ml] * 10),
                margin=bisect(lambda m: worth(None, [m] * 10) - c["price"], -.2, .95),
                forecast_worth=worth(None, path), margin_now=path[0], margin_end=path[-1], last_margin=ml,
                best_margin=ms[best], best_fy=best, median_margin=res["long_run"]["median_margin"], own_growth=own,
                own_years=n)


# ---------------------------------------------------------------- checks beside the value
def quality(hist):
    out = []
    ro = [(a["pbt"] + a.get("interest", 0)) / (a["equity"] + a.get("borrowings", 0)) for a in hist[-10:]
          if a.get("equity") and a.get("pbt") is not None and a["equity"] + a.get("borrowings", 0) > 0]
    if len(ro) >= 3:
        need, hits = math.ceil(.7 * len(ro)), sum(x > .15 for x in ro)
        out.append((f"ROCE above 15% in at least {need} of {len(ro)} years",
                    f"{hits} of {len(ro)} (median {median(ro):.1%})", hits >= need))
    ms = [ebit(a) / a["revenue"] for a in hist[-10:] if a["revenue"] > 0]
    if len(ms) >= 4:
        h = len(ms) // 2
        a, b = sum(ms[:h]) / h, sum(ms[-h:]) / h
        out.append(("Core margin held (fell less than 3 points)", f"{a:.1%} in the first {h} years, {b:.1%} in the last {h}", b >= a - .03))
    xs = [a for a in hist[-10:] if a.get("cfo") is not None]
    if len(xs) >= 3 and sum(a["pat"] for a in xs) > 0:
        r = sum(a["cfo"] for a in xs) / sum(a["pat"] for a in xs)
        out.append(("Cash from operations at least 0.8x profit", f"{r:.2f}x over {len(xs)} years", r >= .8))
    return dict(tests=out, roce=ro[-1] if ro else None)


def shareholding(rows):
    rows = sorted(rows, key=lambda r: r["end"], reverse=True)
    flags = []
    if rows:
        now = rows[0]
        if (now.get("pledged") or 0) > 0:
            flags.append(f"{now['pledged']:.1%} of the promoter's holding is pledged.")
        if len(rows) >= 5:
            old = rows[4]
            if now["promoter"] - old["promoter"] <= -.01:
                flags.append(f"The promoter cut {100*(old['promoter']-now['promoter']):.1f} points over the year.")
            for k, name in (("fii", "FIIs"), ("dii", "DIIs")):
                m = now[k] - old[k]
                if abs(m) >= .03:
                    flags.append(f"{name} {'added' if m > 0 else 'cut'} {abs(m)*100:.1f} points over the year, to {now[k]:.1%}.")
    return dict(rows=rows[:8], flags=flags)


def verdict(p):
    """Hit within 5% of a point target; inside a range; or on the right side of a one-sided one."""
    if p.get("actual") is None:
        return "Still open"
    if p.get("kind") in ("timing", "spending"):
        return "Shown, not counted"
    v, a = p["promised"], p["actual"]
    if isinstance(v, list):
        if v[0] <= a <= v[1]:
            return "Hit"
        v = v[0] if a < v[0] else v[1]
        if a > v:
            return "Overachieved" if not p.get("lower_is_better") else "Missed"
    side = p.get("side")
    if side == "at_least":
        if a >= v:
            return "Hit"
    elif side == "at_most":
        if a <= v:
            return "Hit"
        return "Gross miss" if a > v * 1.15 else "Missed"
    gap = (a - v) / abs(v) * (-1 if p.get("lower_is_better") else 1)
    if side != "at_least" and not isinstance(p["promised"], list) and abs(gap) <= .05:
        return "Hit"
    return "Overachieved" if gap > .05 else "Gross miss" if gap < -.15 else "Missed"


def track_record(ps):
    out = [{**p, "verdict": verdict(p)} for p in ps]
    n = lambda *v: sum(p["verdict"] in v for p in out)
    return dict(items=out, hit=n("Hit", "Overachieved"), missed=n("Missed", "Gross miss"), open=n("Still open"),
                shown=n("Shown, not counted"))


def aspirations(c, R, res):
    """Re-run the target with hoped-for growth in place of the forecast's. Shown, never counted."""
    xs = [g for g in c.get("reading", {}).get("guidance", []) if not g.get("firm") and g.get("company_wide")
          and g["metric"] == "revenue_growth" and g.get("value") is not None and not g.get("rejected")]
    if not xs or res["withheld"] or not res.get("target") or c.get("_inner"):
        return
    v = xs[0]["value"]
    v = sum(v) / 2 if isinstance(v, list) else v
    fy = res["this_year"]["fy"]
    rest = [g for g in c["reading"]["guidance"] if g.get("firm") and g["metric"] not in ("revenue", "revenue_growth")]
    rest = [g for g in rest if g["metric"] not in ("ebitda", "ebitda_margin")]
    rest += [dict(metric="ebitda_margin", fy=y, value=m, firm=True, company_wide=True) for y, m in res["guided_margin"].items()]
    fake = [dict(metric="revenue_growth", fy=fy + i, value=v, firm=True, company_wide=True) for i in (0, 1)]
    alt = value({**c, "_inner": True, "reading": {**c["reading"], "guidance": rest + fake}})
    if alt.get("target"):
        res["aspiration"] = dict(growth=v, target=alt["target"]["price"], quote=xs[0].get("quote"), source=xs[0].get("source"))


def sanity(res):
    """Things a reader should look at before trusting the number."""
    w, c = res["checks"].append, res["company"]
    last = c["annual"][-1]
    if c.get("price_warning"):
        w(c["price_warning"])
    if len(res["routes"]) == 2:
        a, b = (r["value"] for r in res["routes"].values())
        if max(a, b) > 1.4 * min(a, b):
            w(f"The two routes disagree by {max(a,b)/min(a,b)-1:.0%}; find out why before using their average.")
    if len(res["routes"]) == 1 and not res["withheld"]:
        w("Only one route could be used, so nothing cross-checks the fair value.")
    if res.get("fair_value") and not .4 < res["fair_value"] / c["price"] < 2.5:
        w("Fair value is far from the price. Usually that means a wrong input, a one-off in the year, or a business that has changed.")
    y0, y1 = res["forward"][:2]
    if last["pat"] > 0 and y0["pat"] > 1.5 * last["pat"]:
        w(f"This year's profit is forecast {y0['pat']/last['pat']-1:.0%} above last year's.")
    if last["pat"] > 0 and last.get("other_income", 0) > .4 * last.get("pbt", 1e9):
        w("Over 40% of last year's profit before tax was other income.")
    if res["this_year"]["quarters_reported"] == 0:
        w("No quarter of this year is in the data, so this year rests on the record and guidance only.")
    if c["balance"].get("reviewed") and last.get("cash") is not None and not c.get("own_range"):
        gap = treasury(c) - last["cash"] - last.get("lt_deposits", 0)
        if abs(gap) > .1 * c["price"] * c["shares"]:
            w("The reviewed cash is far from last year-end's in `annual`. The past multiples use `annual`, so put both on the same definition.")
    if c.get("kind") == "broker":
        w("Broker: valued on P/E alone. EV/EBITDA is left out because client money and margin-loan funding distort it.")
    if "beta" not in c:
        w("No beta was given or measured; 1.0 is used.")
    if y1["ebit_margin"] > max(ebit(a) / a["revenue"] for a in c["annual"] if a["revenue"] > 0) + .02:
        w("Next year's margin is above the best year on record.")
