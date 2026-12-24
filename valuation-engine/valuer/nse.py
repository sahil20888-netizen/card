"""Closing prices from NSE's public daily archive. One file covers every stock, so peers cost nothing extra."""
import csv
import datetime as dt
import io
import json
import os
import pathlib
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

HOST = "https://nsearchives.nseindia.com"
CACHE = pathlib.Path(os.environ.get("VALUER_CACHE", pathlib.Path.home() / ".cache" / "valuer"))
SERIES = {"EQ", "BE", "BZ", "SM", "ST"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "*/*"})
    for attempt in (1, 2, 3):
        try:
            return urllib.request.urlopen(req, timeout=40).read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if attempt == 3:
                raise
        except OSError:
            if attempt == 3:
                raise


def closes(day):
    """{symbol: close} on a date, or None on a holiday."""
    f = CACHE / f"day-{day}.json"
    if f.exists():
        return json.loads(f.read_text())
    out = {}
    if day.weekday() > 4 and day < dt.date.today() - dt.timedelta(days=3):
        return None                     # the rare weekend session is not worth a request each week
    raw = get(f"{HOST}/products/content/sec_bhavdata_full_{day:%d%m%Y}.csv")
    if raw:
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8", "replace")), skipinitialspace=True):
            if r["DATE1"].strip().lower() != f"{day:%d-%b-%Y}".lower():
                break               # on some holidays NSE serves the previous day's file
            if r["SERIES"].strip() in SERIES:
                out[r["SYMBOL"].strip()] = float(r["CLOSE_PRICE"])
    else:
        mon = f"{day:%b}".upper()
        raw = get(f"{HOST}/content/historical/EQUITIES/{day.year}/{mon}/cm{day:%d}{mon}{day.year}bhav.csv.zip")
        if raw:
            z = zipfile.ZipFile(io.BytesIO(raw))
            for r in csv.DictReader(io.StringIO(z.read(z.namelist()[0]).decode("utf-8", "replace"))):
                if r["SERIES"].strip() in SERIES:
                    out[r["SYMBOL"].strip()] = float(r["CLOSE"])
    if out:
        ix = get(f"{HOST}/content/indices/ind_close_all_{day:%d%m%Y}.csv")
        if ix:
            for r in csv.DictReader(io.StringIO(ix.decode("utf-8", "replace"))):
                if r["Index Name"].strip().lower() == "nifty 50":
                    out["^NIFTY50"] = float(r["Closing Index Value"])
    if out or day < dt.date.today() - dt.timedelta(days=3):
        CACHE.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(out))
        tmp.replace(f)
    return out or None


def last_trading(day, back=6):
    for i in range(back + 1):
        x = closes(day - dt.timedelta(days=i))
        if x:
            return day - dt.timedelta(days=i), x
    return None


def month_ends(end, years):
    out, y, m = [], end.year, end.month
    for _ in range(int(years * 12)):
        first = dt.date(y, m, 1)
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
        out.append(first - dt.timedelta(days=1))
    return sorted(out) + [end]


def fridays(end, weeks):
    f = end - dt.timedelta(days=(end.weekday() - 4) % 7)
    out = [f - dt.timedelta(weeks=i) for i in range(weeks)][::-1]
    return out + ([end] if end != f else [])


def panel(days, workers=8):
    """[(iso date, {symbol: close})] for the last trading day on or before each date."""
    with ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(last_trading, days))
    seen, out = set(), []
    for g in got:
        if g and g[0] not in seen:
            seen.add(g[0])
            out.append((g[0].isoformat(), g[1]))
    return out


def column(pan, symbol, aliases=()):
    out = []
    for day, x in pan:
        for s in (symbol, *aliases):
            if s in x:
                out.append((day, x[s]))
                break
    return out
