"""Monthly multiples from prices and annual figures, on the same footing the fair value uses."""
from statistics import median

from .model import RULES, d, fy_of


def todays_basis(annual, events, now_shares):
    """{fy: share count on today's basis}, to go with prices adjusted for every split and bonus.

    events: [(iso date, ratio)]. A source may state old counts at today's face value (Screener's page: splits already
    in, bonuses not) or as they were (its Excel export: neither in). Either way, an event still missing from the old
    counts shows as a jump between the year before it and its own year, and only those are applied.
    """
    cnt = {a["fy"]: a["shares"] for a in annual if a.get("shares")}
    out = dict(cnt)
    for day, ratio in events:
        f = fy_of(d(day))
        before = cnt.get(f - 1)
        after = cnt.get(f, now_shares if cnt and f > max(cnt) else None)
        if not before or not after:
            continue
        jump = after / before
        if abs(jump / ratio - 1) > .15:         # not this event alone: a split with a bonus on the same day shows
            ratio = jump if jump > 1.3 else 1   # only the bonus; a small jump is an ordinary share issue
        for y in cnt:
            if y < f:
                out[y] *= ratio
    return out


def series(c, months, this_year=None, events=()):
    """months: [(iso date, close adjusted for splits and bonuses)]; events: those splits and bonuses. Returns {'pe': [...], 'ev': [...], 'trailing_pe': ..., 'trailing_ev': ...}."""
    annual = {a["fy"]: a for a in c["annual"]}
    last = max(annual)
    start = c.get("break_fy") or 0
    sh = todays_basis(c["annual"], events, c["shares"])
    out = dict(pe=[], ev=[], trailing_pe=[], trailing_ev=[])
    kept = 1 - c.get("minority_share", 0)
    for m, p in months:
        fy = fy_of(d(m))
        cap = p * sh.get(fy, c["shares"])
        prev = annual.get(fy - 1)
        if fy < start:
            continue
        # The year in progress: its actual if reported since, otherwise the forecast.
        a = annual.get(fy) or (this_year if this_year and fy == last + 1 else None)
        bal = prev or a
        if not a or not bal:
            continue
        cash = 0 if c.get("kind") == "broker" else bal.get("cash", 0) + bal.get("lt_deposits", 0)
        t = a.get("tax_rate") or (min(.35, max(.1, a["tax"] / a["pbt"])) if a.get("pbt", 0) > 0 else .25)
        inc = min(max(a.get("other_income", 0), 0), RULES["cash_yield"] * cash) * (1 - t)
        core = (a["pat"] - inc) * kept
        net = bal.get("cash", 0) - bal.get("borrowings", 0)
        mi = bal.get("minority", 0)
        if core > 0 and cap > cash and (cap - cash) / core <= RULES["pe_max"] * 1.5:
            out["pe"].append((m, (cap - cash) / core))
        if a["ebitda"] > 0 and cap - net + mi > 0 and (cap - net + mi) / a["ebitda"] <= RULES["ev_max"] * 1.5:
            out["ev"].append((m, (cap - net + mi) / a["ebitda"]))
        # Trailing, for peers: the last full year known by then (results take two months)
        k = annual.get(fy - 1 if d(m).month not in (4, 5) else fy - 2)
        if k and k["pat"] > 0:
            out["trailing_pe"].append((m, cap / (k["pat"] * kept)))
        if k and k["ebitda"] > 0:
            out["trailing_ev"].append((m, (cap - net + mi) / k["ebitda"]))
    return out


def premium(mine, theirs, min_months=24):
    """Median monthly ratio of my trailing multiple to the peers' median that month."""
    maps = [dict(t) for t in theirs]
    rs = []
    for m, v in mine:
        xs = [t[m] for t in maps if m in t]
        if len(xs) >= 3:
            rs.append(v / median(xs))
    return (median(rs), len(rs)) if len(rs) >= min_months else (None, len(rs))
