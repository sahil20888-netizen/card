# Method

Recovered from two sample reports (Intellect Design Arena and Groww, 24 December 2026) by testing formulas against
their printed numbers. **Confirmed** means the printed inputs give the printed answer. **Inferred** means it fits, but
other rules would fit too. **Ours** means the reports do not say, so a rule was chosen. All constants are in `RULES`
in `valuer/model.py`; a company file can override them under `rules`.

| Step | Rule | Status |
|---|---|---|
| Cost of equity | bond yield + beta × 7.1% | Confirmed (13.6%) |
| Guided revenue | growth = (guided ÷ last)^(1/years) − 1, used for each year up to the guided one | Confirmed (14.7%) |
| Guided margin | straight line from last year's EBITDA margin to the guided one | Confirmed (₹771 Cr) |
| This year from the quarters | last year × (1 + growth so far) | Confirmed for Groww revenue and profit; Intellect revenue within 0.3% |
| Blend with guidance | weight on quarters = (quarters reported + 1) ÷ 5 | Inferred (EBITDA 703 against 701) |
| Growth fade | straight line to the bond yield over 5 years | Confirmed (14.7, 12.9, 11.0 ... 5.4) |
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
| Keep, per company | fitted to its own monthly record, pulled toward 0.67 | Ours |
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
- **Beta** is measured here on weekly prices against the Nifty 50, so it will not match the 1.16 the report uses.
- **Bond yield.** The default is 6.5%, not the 5.4% in the reports. It also sets long-run growth. Set `rules.rf` to
  the current ten-year yield when you value something.

## What the calibration does and does not show

One full company was available. Intellect's usual multiples and its two `keep` values are fed in from its report, so
the match tests the arithmetic from there on, not whether the engine would find the same range from raw prices.
Nothing here shows that the targets come true. That needs a back-test, which has not been done.

## Limits

- Banks, lenders and insurers are refused: they need a book-value model.
- Conglomerates and holding companies are valued as one business; there is no sum of the parts.
- Cyclical companies are priced on this year's earnings, which misleads at a peak or a trough.
