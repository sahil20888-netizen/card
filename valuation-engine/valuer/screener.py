"""Financials from Screener.in: either its "Export to Excel" workbook or its public company page."""
import datetime as dt
import html
import json
import re

from .nse import get

BASE = "https://www.screener.in"
MON = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def num(x):
    if x is None or isinstance(x, (int, float)):
        return x
    x = re.sub(r"[,%₹\s]", "", str(x))
    try:
        return float(x)
    except ValueError:
        return None


def month_end(s):
    if isinstance(s, (dt.datetime, dt.date)):
        y, m = s.year, s.month
    else:
        g = re.match(r"([A-Z][a-z]{2})\s+(\d{4})", str(s).strip())
        if not g:
            return None
        y, m = int(g[2]), MON[g[1]]
    return (dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)).isoformat()


def annual_rows(dates, col):
    """col(name) -> list aligned with dates."""
    out = []
    for i, day in enumerate(dates):
        if not day or day[5:7] != "03":
            continue
        g = lambda k: (lambda v: v[i] if v and i < len(v) and v[i] is not None else None)(col(k))
        sales, ebitda = g("sales"), g("ebitda")
        if not sales or ebitda is None:
            continue
        r = dict(fy=int(day[:4]), revenue=sales, ebitda=ebitda)
        for k in ("depreciation", "other_income", "interest", "pbt", "tax", "pat", "borrowings", "cash", "cfo", "shares"):
            if g(k) is not None:
                r[k] = g(k)
        if g("capital") is not None and g("reserves") is not None:
            r["equity"] = g("capital") + g("reserves")
        if g("investments") is not None:   # liquid funds and stakes: outside EBITDA, so counted with the cash at book
            r["cash"] = (r.get("cash") or 0) + g("investments")
        r.setdefault("pat", 0)
        out.append(r)
    return out


# ------------------------------------------------------------------ Excel export
def from_excel(path, symbol):
    import openpyxl
    ws = openpyxl.load_workbook(path, data_only=True, read_only=True)["Data Sheet"]
    sect, table = "META", {}
    for row in ws.iter_rows(values_only=True):
        k = str(row[0]).strip() if row and row[0] is not None else ""
        if k.rstrip(":").upper() in ("PROFIT & LOSS", "QUARTERS", "BALANCE SHEET", "CASH FLOW", "PRICE", "DERIVED", "META"):
            sect = k.rstrip(":").upper()
        elif k:
            table.setdefault((sect, k), list(row[1:]))
    t = lambda s, k: table.get((s, k))
    dates = [month_end(x) if x else None for x in t("PROFIT & LOSS", "Report Date") or []]
    pl = lambda k: [num(x) for x in t("PROFIT & LOSS", k) or []]
    n = len(dates)
    costs = ["Raw Material Cost", "Power and Fuel", "Other Mfr. Exp", "Employee Cost", "Selling and admin", "Other Expenses"]
    at = lambda xs, i: (xs[i] if i < len(xs) and xs[i] is not None else 0)
    ebitda = [at(pl("Sales"), i) - sum(at(pl(x), i) for x in costs) + at(pl("Change in Inventory"), i) for i in range(n)]
    bs, cf = (lambda k: [num(x) for x in t("BALANCE SHEET", k) or []]), (lambda k: [num(x) for x in t("CASH FLOW", k) or []])
    m = dict(sales=pl("Sales"), ebitda=ebitda, depreciation=pl("Depreciation"), other_income=pl("Other Income"),
             interest=pl("Interest"), pbt=pl("Profit before tax"), tax=pl("Tax"), pat=pl("Net profit"),
             capital=bs("Equity Share Capital"), reserves=bs("Reserves"), borrowings=bs("Borrowings"),
             cash=bs("Cash & Bank"), investments=bs("Investments"), cfo=cf("Cash from Operating Activity"),
             shares=[x / 1e7 if x else None for x in bs("No. of Equity Shares")])
    q = lambda k: [num(x) for x in t("QUARTERS", k) or []]
    quarters = []
    for i, x in enumerate(t("QUARTERS", "Report Date") or []):
        if x and at(q("Sales"), i):
            quarters.append(dict(end=month_end(x), revenue=at(q("Sales"), i), ebitda=at(q("Operating Profit"), i),
                                 depreciation=at(q("Depreciation"), i), other_income=at(q("Other Income"), i),
                                 interest=at(q("Interest"), i), pat=at(q("Net profit"), i)))
    meta = {k: v for (s, k), v in table.items() if s == "META"}
    first = lambda k: next((x for x in meta.get(k, []) if x is not None), None)
    years = annual_rows(dates, m.get)
    price, cap = num(first("Current Price")), num(first("Market Capitalization"))
    shares = cap / price if price and cap else (years[-1].get("shares") if years else None)
    dps = (lambda d: d[-1] if d and d[-1] else 0)([x for x in pl("Dividend Amount") if x is not None])
    return finish(dict(symbol=symbol, name=first("COMPANY NAME") or symbol, price=price, shares=shares,
                       annual=years, quarters=quarters, dps=(dps / shares if shares else 0), source="Screener Excel export"))


# ------------------------------------------------------------------ public page
def tables(page, section):
    g = re.search(rf'<section[^>]*id="{section}".*?</section>', page, re.S)
    if not g:
        return [], {}
    t = re.search(r"<table.*?</table>", g[0], re.S)
    if not t:
        return [], {}
    clean = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
    rows = [[clean(x) for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)] for r in re.findall(r"<tr.*?</tr>", t[0], re.S)]
    rows = [r for r in rows if r]
    return rows[0][1:], {re.sub(r"\s*\+$", "", r[0]): [num(x) for x in r[1:]] for r in rows[1:]}


def from_page(page, symbol, schedule=lambda parent, section: {}):
    ph, pl = tables(page, "profit-loss")
    bh, bs = tables(page, "balance-sheet")
    ch, cf = tables(page, "cash-flow")
    qh, qt = tables(page, "quarters")
    if not pl:
        raise ValueError(f"No profit and loss table on the page for {symbol}")
    lender = "Financing Profit" in pl or "Revenue" in pl and "Sales" not in pl
    dates = [month_end(x) for x in ph]
    align = lambda head, tab, k: [dict(zip([month_end(h) for h in head], tab.get(k, []))).get(x) for x in dates]
    P = lambda k: align(ph, pl, k)
    pbt, taxp, np = P("Profit before tax"), P("Tax %"), P("Net Profit")
    extra = schedule("Other Assets", "balance-sheet")
    cash = [extra.get(x, {}).get("Cash Equivalents") for x in dates]
    m = dict(sales=P("Sales") if "Sales" in pl else P("Revenue"), ebitda=P("Operating Profit") if not lender else P("Financing Profit"),
             depreciation=P("Depreciation"), other_income=P("Other Income"), interest=P("Interest"), pbt=pbt, pat=np,
             tax=[a - b if a is not None and b is not None else None for a, b in zip(pbt, np)],
             capital=align(bh, bs, "Equity Capital"), reserves=align(bh, bs, "Reserves"), borrowings=align(bh, bs, "Borrowings"),
             cash=cash, investments=align(bh, bs, "Investments"), cfo=align(ch, cf, "Cash from Operating Activity"))
    price = cap = fv = None
    for name, body in re.findall(r'<span class="name">\s*(.*?)\s*</span>(.*?)</li>', page, re.S):
        v = re.findall(r'class="number">([\d,.\-]+)<', body)
        if v and name == "Market Cap":
            cap = num(v[0])
        elif v and name == "Current Price":
            price = num(v[0])
        elif v and name == "Face Value":
            fv = num(v[0])
    if fv:                              # share count each year, from paid-up capital at today's face value
        m["shares"] = [x / fv if x else None for x in m["capital"]]
    years = annual_rows(dates, m.get)
    if not years:
        raise ValueError(f"{symbol} has no March year-end accounts; other year-ends are not supported")
    eps, pay = P("EPS in Rs"), P("Dividend Payout %")
    shares = cap / price if cap and price else years[-1].get("shares")
    quarters = []
    for i, h in enumerate(qh):
        g = lambda *ks: next((qt[k][i] for k in ks if k in qt and i < len(qt[k])), None) or 0
        if g("Sales", "Revenue"):
            quarters.append(dict(end=month_end(h), revenue=g("Sales", "Revenue"), ebitda=g("Operating Profit", "Financing Profit"),
                                 depreciation=g("Depreciation"), other_income=g("Other Income"), interest=g("Interest"), pat=g("Net Profit")))
    sh, st = tables(page, "shareholding")
    s = lambda k, i: (st.get(k, [None] * (i + 1))[i] or 0) / 100
    holding = [dict(end=month_end(h), promoter=s("Promoters", i), fii=s("FIIs", i), dii=s("DIIs", i)) for i, h in enumerate(sh)]
    li = [i for i, x in enumerate(dates) if x and years and x.startswith(str(years[-1]["fy"]) + "-03")]
    c = dict(symbol=symbol, price=price, shares=shares, annual=years, quarters=quarters, shareholding=holding, source="Screener.in company page")
    g = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    c["name"] = html.unescape(re.sub(r"<[^>]+>", "", g[1])).strip() if g else symbol
    if li and eps[li[0]] is not None and np[li[0]] and np[li[0]] > 0 and years[-1].get("shares"):
        c["minority_share"] = max(0, round(1 - eps[li[0]] * years[-1]["shares"] / np[li[0]], 3))
        if c["minority_share"] < .02 or c["minority_share"] > .6:
            c["minority_share"] = 0
        c["dps"] = eps[li[0]] * (pay[li[0]] or 0) / 100
    if lender:
        c["kind"] = "lender"
    c = finish(c)
    end = month_end(bh[-1]) if bh else None
    if end and end > c["balance"]["as_of"] and end in extra:      # a half-year balance sheet is newer
        c["balance"].update(as_of=end, debt=(bs.get("Borrowings") or bs.get("Borrowing") or [0])[-1] or 0,
                            cash=(extra[end].get("Cash Equivalents") or 0) + (bs.get("Investments", [0])[-1] or 0))
    return c


def fetch(symbol):
    for kind in ("consolidated/", ""):
        raw = get(f"{BASE}/company/{symbol}/{kind}")
        page = raw.decode("utf-8", "replace") if raw else ""
        head, pl = tables(page, "profit-loss")
        if pl and any(x for x in (pl.get("Sales") or pl.get("Revenue") or [])):
            break
    else:
        raise ValueError(f"Screener has no financials for {symbol}")
    cid = re.search(r'data-company-id="(\d+)"', page)

    def schedule(parent, section):
        if not cid:
            return {}
        q = f"{BASE}/api/company/{cid[1]}/schedules/?parent={parent.replace(' ', '+')}&section={section}" + ("&consolidated=" if kind else "")
        out = {}
        for name, row in json.loads(get(q) or b"{}").items():
            if isinstance(row, dict):
                for h, v in row.items():
                    if month_end(h):
                        out.setdefault(month_end(h), {})[name] = num(v)
        return out
    return from_page(page, symbol, schedule)


def finish(c):
    """Opening balance sheet for the bridge, plus a list of what the source could not give."""
    if not c["annual"]:
        raise ValueError("No March year-end annual figures found")
    a = c["annual"][-1]
    c["balance"] = dict(as_of=f"{a['fy']}-03-31", cash=a.get("cash") or 0, lt_deposits=0, debt=a.get("borrowings") or 0, minority=0)
    c["to_check"] = ["Cash is cash and bank plus all investments at book value, long-term deposits are not split out and minority interest is 0; confirm against the latest balance sheet.",
                     "Other income may include one-offs."]
    if a.get("cash") is None:
        c["to_check"].append("Cash was not in the source and is set to 0.")
    return c
