import argparse
import datetime as dt
import json
import pathlib
import sys

from . import build, log, model, reading, report, screener


def write(path, c):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(c, indent=1, ensure_ascii=False))


def source(symbol, excel_dir):
    for f in pathlib.Path(excel_dir or ".").glob("*.xlsx") if excel_dir else ():
        if f.stem.upper() == symbol:
            return screener.from_excel(f, symbol)
    return screener.fetch(symbol)


def main():
    ap = argparse.ArgumentParser(prog="valuer", description="Fair value and one-year target for Indian listed companies")
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="build companies/SYMBOL.json from Screener and NSE prices")
    f.add_argument("symbol")
    f.add_argument("--peers", default="", help="comma-separated NSE symbols, eight or more is best")
    f.add_argument("--excel", help="folder of Screener exports named SYMBOL.xlsx, used in place of the website")
    f.add_argument("--formerly", default="", help="earlier NSE symbols of the same company")
    f.add_argument("--break-fy", type=int, help="first full fiscal year of the business as it is now")
    f.add_argument("--kind", choices=["broker", "lender", "insurer"], help="brokers are valued on P/E only; lenders and insurers are refused")
    f.add_argument("--date", type=dt.date.fromisoformat)
    f.add_argument("--dir", default="companies")
    v = sub.add_parser("value", help="value a company file and write the report")
    v.add_argument("file")
    v.add_argument("--docs", help="folder of .txt filings to check quotes against")
    v.add_argument("--out", default="out")
    v.add_argument("--no-pdf", action="store_true")
    v.add_argument("--no-log", action="store_true", help="a trial run: leave it out of the log")
    s = sub.add_parser("score", help="check logged valuations against what happened")
    s.add_argument("--out", default="out")
    b = sub.add_parser("backtest", help="test the targets on past years")
    b.add_argument("--stocks", type=int, default=240)
    b.add_argument("--collect", action="store_true", help="download the data first; can be stopped and resumed")
    b.add_argument("--out", default="out")
    a = ap.parse_args()
    if a.cmd == "backtest":
        from . import backtest
        return backtest.main(a.stocks, a.collect, a.out)
    if a.cmd == "score":
        text = log.report(log.read())
        path = pathlib.Path(a.out) / "LOG.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return print(text)
    if a.cmd == "fetch":
        sym = a.symbol.upper()
        path = pathlib.Path(a.dir) / f"{sym}.json"
        c = source(sym, a.excel)
        if path.exists():               # a refresh keeps the reading and the judgement calls
            old = build.load(path)
            for k in ("reading", "opinions", "break_fy", "rules", "own_weight", "peers", "kind"):
                if k in old:
                    c[k] = old[k]
            if old["balance"].get("reviewed") and old["balance"]["as_of"] >= c["balance"]["as_of"]:
                c["balance"] = old["balance"]
        if a.kind:
            c["kind"] = a.kind
        if a.break_fy:
            c["break_fy"] = a.break_fy
        peers = []
        for s in filter(None, a.peers.upper().split(",")):
            try:
                peers.append(source(s.strip(), a.excel))
            except Exception as e:
                print(f"peer {s} left out: {e}", file=sys.stderr)
        aliases = [x for x in a.formerly.upper().split(",") if x]
        build.complete(c, peers, a.date, aliases=aliases)
        write(path, c)
        print(f"{path}: {len(c['annual'])} years, {len(c['quarters'])} quarters, "
              f"{len(c['multiple_history']['pe'])} monthly P/Es, {len(peers)} peers")
        for x in c["to_check"]:
            print("check:", x)
        return
    c = build.load(a.file)
    for p in reading.check(c, a.docs):
        print("reading:", p, file=sys.stderr)
    try:
        r = model.value(c)
    except model.CannotValue as e:
        sys.exit(f"Cannot value {c.get('symbol')}: {e}")
    out = report.write(r, a.out, pdf=not a.no_pdf)
    print(report.summary(r))
    for x in r["checks"]:
        print("check:", x)
    print("report:", out)
    if not a.no_log and "calibration" not in c.get("source", ""):
        print("logged in" if log.add(r) else "already in", log.PATH)


if __name__ == "__main__":
    main()
