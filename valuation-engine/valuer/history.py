"""Monthly multiples from prices and annual figures, on the same footing the fair value uses."""
import datetime as dt
from statistics import median

from .model import RULES, d, fy_of


def shares_by_month(annual, months, now_shares):
    """Shares in issue each month. A bonus or split inside a year is placed at the month the price fell by it."""
    cnt = {a["fy"]: a["shares"] for a in annual if a.get("shares")}
    out = {}
    for i, (m, p) in enumerate(months):
        fy = fy_of(d(m))
        new, old = cnt.get(fy, now_shares), cnt.get(fy - 1)
        n = new
        if old and new / old >= 1.15:
            yr = [(a, b) for a, b in zip(months, months[1:]) if fy_of(d(b[0])) == fy]
            if yr:
                drop = min(yr, key=lambda ab: ab[1][1] / ab[0][1])
                if drop[1][1] / drop[0][1] < (old / new) * 1.3:    # a real split shows in the price
                    n = old if m < drop[1][0] else new
        out[m] = n
    return out


def series(c, months, this_year=None):
    """months: [(iso date, unadjusted close)]. Returns {'pe': [...], 'ev': [...], 'trailing_pe': ..., 'trailing_ev': ...}."""
    annual = {a["fy"]: a for a in c["annual"]}
    last = max(annual)
    start = c.get("break_fy") or 0
    sh = shares_by_month(c["annual"], months, c["shares"])
    out = dict(pe=[], ev=[], trailing_pe=[], trailing_ev=[])
    kept = 1 - c.get("minority_share", 0)
    for m, p in months:
        fy = fy_of(d(m))
        cap = p * sh[m]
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
