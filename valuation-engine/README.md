# Valuer

Gives an Indian listed company a fair value and a one-year target, with a full PDF report. `METHOD.md` has every rule
and how sure we are of it.

## Easiest way

In Claude Code, in this repository: **`/value-stock TCS`**. Claude fetches the figures, reads the filings, picks peers,
runs the engine and gives you the PDF.

## By hand

Needs Python 3.10+. Excel import also needs `pip install openpyxl`. A PDF needs Chrome or Chromium; without it you get
the same report as HTML.

    cd valuation-engine
    python3 -m valuer fetch INTELLECT --peers OFSS,NEWGEN,AURIONPRO,NUCLEUS,TANLA,ZENSARTECH,KPITTECH,CYIENT
    python3 -m valuer value companies/INTELLECT.json --docs documents/INTELLECT

`fetch` writes `companies/SYMBOL.json`. Open it, correct what needs correcting, then run `value`. Fetching again keeps
your reading, opinions and peer choices.

- **Financials** come from Screener.in. If it cannot be reached, use "Export to Excel" there, save each file as
  `SYMBOL.xlsx` in one folder, and add `--excel that/folder`.
- **Prices** come from NSE's daily archive. The first run downloads about 220 days; they are kept for later runs.

## Always check

1. `balance`: cash, long-term deposits, debt and minority interest from the latest half-year balance sheet. Then set
   `"reviewed": true`.
2. `rules.rf`: the ten-year government bond yield less India's default spread. 5.4% is built in; see `METHOD.md`.
3. `break_fy`: set it if a merger, demerger or big acquisition made this a different business.
4. Any warning the engine prints.

## Back-test

    python3 -m valuer backtest --collect    # once, several minutes, can be resumed
    python3 -m valuer backtest

Results so far are in `BACKTEST.md`: the targets have shown no skill at picking stocks. Read that before acting on one.

## Tests

    python3 tests/test_engine.py -v

Not investment advice.
