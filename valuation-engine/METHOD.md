# Method

## The main reading: the mean/median zone (ours)

A stock tends to be valued around its own average, so the first thing each report shows is where that is.

1. Take every month-end P/E (cash taken out) and EV/EBITDA on the stock's own record, up to ten years, or since the
   business last changed. At least 24 months are needed.
2. Find each multiple's **median** and its **mean**, pulling in the outer 5% at each end before averaging.
3. Turn all four into prices with this year's earnings. The **zone** runs from the lowest to the highest.
4. Say how far the price is from it, and how often stocks that far away got there in the back-test.

Peers and guidance do not set the averages; guidance does affect this year's earnings. Fair value and the one-year
target, below, are the second reading.

What the back-test found (`BACKTEST.md`):

- **More than 50% below the zone:** 62% reached it within three years, against 50% of all stocks moving that far. The
  zone beat "any stock" from five of six starting years. This is the one place where it adds something.
- **Less than 50% below:** no edge. They reached it often, but any stock rose that far just as often.
- **Above the zone:** no reason to sell. They fell back to it less often than any stock fell that far, or about as often.

The three-year windows overlap and there are only six of them, so treat even the first finding as a lean, not a law.

## The other rules

Recovered from two sample reports (Intellect Design Arena and Groww, 24 December 2026) by testing formulas against
their printed numbers. **Confirmed** means the printed inputs give the printed answer. **Inferred** means it fits, but
other rules would fit too. **Ours** means the reports do not say, so a rule was chosen. All constants are in `RULES`
in `valuer/model.py`; a company file can override them under `rules`.

| Step | Rule | Status |
|---|---|---|
| Cost of equity | risk-free 5.4% + beta × 7.1% | Confirmed (13.6%) |
| Guided revenue | growth = (guided ÷ last)^(1/years) − 1, used for each year up to the guided one | Confirmed (14.7%) |
| Guided margin | straight line from last year's EBITDA margin to the guided one | Confirmed (₹771 Cr) |
| This year from the quarters | last year × (1 + growth so far) | Confirmed for Groww revenue and profit; Intellect revenue within 0.3% |
| Blend with guidance | weight on quarters = (quarters reported + 1) ÷ 5 | Inferred (EBITDA 703 against 701) |
| Growth fade | straight line to the risk-free rate over 5 years | Confirmed (14.7, 12.9, 11.0 ... 5.4) |
| Margin fade | each year keeps 68% of the gap to the settled margin (midway between long-run median and last year) | Inferred |
| Depreciation, other income, finance cost | this year's run rate, held flat | Confirmed |
| Tax | moves to 25.17% over 4 years | Confirmed |
| P/E route | multiple × (EPS less interest on cash) + cash a share | Inferred (+2.7%) |
| Interest on cash | other income, up to 7.25% of the cash | Inferred |
| EV/EBITDA route | multiple × EBITDA + cash − debt − minorities; long-term deposits are left out | Confirmed |
| Usual multiple | median of monthly multiples on that fiscal year's earnings; the range is the middle half | Middle confirmed, monthly basis inferred |
| Fair value | plain average of the routes | Confirmed |
| Next 12 months | this year and next, weighted by days left to 31 March | Confirmed (EPS 44, EBITDA 896) |
| Multiple in a year | usual × (today ÷ usual)^keep; keep is about 0.67 | Confirmed for EV; the P/E figures imply 0.75 |
| Keep, per company | none: 0.67 for all. Fitting it to one company's eight or so independent years proved unreliable | Ours |
| Spread of the multiple | the company's own record averaged with a 0.42 prior | Ours |
| Spread of outcomes | 10,000 runs, earnings and multiple both lognormal | Shape confirmed; the split between the two is ours |
| Pay up to | (target + dividend) ÷ (1 + return) | Confirmed |
| Earnings power | after-tax operating profit at the settled margin ÷ cost of capital + net cash | Inferred (−7.7%) |
| What the price assumes | ten-year cash flows, solved for growth or for margin | Inferred (growth −3%, margin −11%) |
| Peers | six closest on ROE, margin, debt, size and growth; median × usual premium; under six is a check only | Confirmed as described; the distance scales are ours |
| Own record against peers | months of record ÷ 48, at most 75% when six peers pass; with no peers, 24 months are needed | Ours (gives Groww about the 25/75 its report shows) |
| Changed business | earlier years are ignored; no value until a full year is reported | Confirmed (Groww) |
| Promise verdicts, shareholding flags, record tests | thresholds as printed in the reports | Confirmed |
| Stage | 30-week average, 1% slope over 4 weeks, two weeks to confirm | Average confirmed (₹646, ₹205); **labels differ** |

## Where this differs on purpose

- **Stage.** The report calls Intellect "basing" and Groww "topping". By Weinstein's definition Intellect (price 23%
  below a falling average) is declining and Groww (18% above a rising one) is advancing, and that is what this prints.
- **Beta** is measured here on weekly prices against the Nifty 50: 1.23 for Intellect against the report's 1.16.

## The 5.4%

The report calls it "G-sec", but the ten-year yield was about 7.2% in December 2026. 5.4% fits the yield less India's
sovereign default spread, which is the usual partner of a 7.1% premium that already includes country risk (inferred).
It also sets long-run growth. To update it, take the spread off the yield; putting in the raw yield counts country risk twice.

## What the calibration does and does not show

One full company was available. Intellect's usual multiples and its two `keep` values are fed in from its report, so
the match tests the arithmetic from there on, not whether the engine would find the same range from raw prices.

A second check starts from raw NSE prices and Screener figures, with the report's guidance added and no peers counted:

| Intellect | Engine | Report |
|---|---|---|
| Usual P/E (range) | 27.7 (22.2 to 36.3) | 30.5 (22.9 to 38.0) |
| Usual EV/EBITDA (range) | 18.8 (14.8 to 23.2) | 20.1 (16.2 to 24.1) |
| Fair value | ₹910 | ₹992 |
| One-year target | ₹778 | ₹755 |

## Do the one-year targets come true?

No better than today's price does. `BACKTEST.md` has the results: 1,187 valuations of 168 stocks, 2018 to 2026.

- The target's typical error was 0.255 log points; simply guessing today's price gave 0.238.
- Rank correlation between predicted and actual return was 0.00 (90% range -0.12 to +0.11, from only eight dates).
- The ranges were honest: 83% of prices fell between the bad and the good year, against 80% promised.
- The chance of a loss points the right way but is too sure of itself: 74% predicted was 52% in fact, 13% was 30%.
- Multiples did move toward their usual level: about half the gap was left after a year, not the 67% assumed. The
  figure swung from 6% to 91% between years, so the constant has been left alone and not tuned to this sample.

What it does not cover: guidance, peers and the reading of filings, because dated records of those were not available.
It uses accounts as Screener shows them now, a beta of 1 (which does not affect the target), and no quarters except in
one late check. Stocks were chosen from NSE's June 2018 list, but 22 have no data today; a few of those failed outright
(JPASSOCIAT, MANPASAND, KWALITY), which flatters average returns slightly.

## Limits

- Brokers (`--kind broker`) are valued on P/E alone: client money and margin-loan funding distort their cash and EV.
  The original counts EV/EBITDA for Groww.
- Investments are counted with cash at book value. A large listed stake is worth more; adjust `balance` for it.
- Banks, lenders and insurers are refused: they need a book-value model.
- Conglomerates and holding companies are valued as one business; there is no sum of the parts.
- Cyclical companies are priced on this year's earnings, which misleads at a peak or a trough.
