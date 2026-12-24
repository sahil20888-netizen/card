# Back-test, run 2026-12-24

1187 valuations of 168 stocks, on 30 June of 2018 to 2025, each checked a year later. Prices only, no dividends.

## Do prices return to the mean/median zone?

Reached: a month-end close got to the near edge of the zone as it stood on the first day. Any stock: how often all stocks on the same dates moved that far, whatever their own zone. Only the difference is due to the zone.

| Price was | Gap to zone | Within | Cases | Reached | Any stock | Difference | Return against all stocks |
|---|---|---|---|---|---|---|---|
| below | under 10% | 1 year | 103 | 75% | 75% | -0 pts | +0% |
| below | under 10% | 2 years | 87 | 87% | 88% | -0 pts | -6% |
| below | under 10% | 3 years | 81 | 93% | 93% | -1 pts | -19% |
| below | 10% to 25% | 1 year | 123 | 58% | 62% | -4 pts | -3% |
| below | 10% to 25% | 2 years | 111 | 78% | 79% | -1 pts | -8% |
| below | 10% to 25% | 3 years | 104 | 95% | 89% | +6 pts | -8% |
| below | 25% to 50% | 1 year | 115 | 35% | 33% | +2 pts | +0% |
| below | 25% to 50% | 2 years | 110 | 61% | 60% | +1 pts | -4% |
| below | 25% to 50% | 3 years | 103 | 74% | 76% | -3 pts | -24% |
| below | over 50% | 1 year | 149 | 22% | 17% | +5 pts | -0% |
| below | over 50% | 2 years | 141 | 47% | 39% | +8 pts | +4% |
| below | over 50% | 3 years | 137 | 62% | 50% | +12 pts | +16% |
| above | under 10% | 1 year | 106 | 64% | 61% | +3 pts | -8% |
| above | under 10% | 2 years | 83 | 59% | 61% | -2 pts | -15% |
| above | under 10% | 3 years | 71 | 56% | 61% | -4 pts | -12% |
| above | 10% to 25% | 1 year | 176 | 34% | 41% | -7 pts | -4% |
| above | 10% to 25% | 2 years | 149 | 38% | 48% | -10 pts | -7% |
| above | 10% to 25% | 3 years | 118 | 33% | 47% | -14 pts | -18% |
| above | 25% to 50% | 1 year | 160 | 15% | 15% | +0 pts | -0% |
| above | 25% to 50% | 2 years | 135 | 20% | 24% | -4 pts | -5% |
| above | 25% to 50% | 3 years | 89 | 16% | 22% | -6 pts | -13% |
| above | over 50% | 1 year | 57 | 2% | 2% | -0 pts | +10% |
| above | over 50% | 2 years | 48 | 6% | 5% | +2 pts | +14% |
| above | over 50% | 3 years | 32 | 3% | 4% | -1 pts | +5% |

| Ranking by distance to the zone | Average rank correlation | Dates | By date |
|---|---|---|---|
| 1 year on | -0.007 | 8 | -0.05, -0.28, +0.22, -0.17, +0.16, +0.13, +0.05, -0.12 |
| 2 years on | +0.032 | 7 | -0.26, -0.01, +0.20, -0.02, +0.27, +0.13, -0.09 |
| 3 years on | +0.086 | 6 | -0.18, -0.05, +0.23, +0.20, +0.23, +0.08 |

## Typical error (median, log points; lower is better)

| Guess for the price in a year | Error |
|---|---|
| Earnings grow, multiple stays as it is | 0.234 |
| Today's price | 0.238 |
| Today's price + 12.5% | 0.249 |
| The target | 0.255 |
| Fair value | 0.392 |

## Year by year

| From | Stocks | Median return predicted | Median return | Target's error | Price + 12.5%'s error | Rank correlation |
|---|---|---|---|---|---|---|
| 2018-06-30 | 140 | +2% | -7% | 0.204 | 0.237 | -0.00 |
| 2019-06-30 | 147 | +8% | -18% | 0.331 | 0.350 | -0.29 |
| 2020-06-30 | 141 | +9% | +64% | 0.424 | 0.397 | +0.19 |
| 2021-06-30 | 141 | -5% | -10% | 0.219 | 0.241 | -0.18 |
| 2022-06-30 | 146 | +6% | +24% | 0.220 | 0.138 | +0.16 |
| 2023-06-30 | 155 | -0% | +55% | 0.437 | 0.358 | +0.09 |
| 2024-06-30 | 157 | -9% | -3% | 0.170 | 0.208 | +0.10 |
| 2025-06-30 | 160 | -3% | -4% | 0.190 | 0.206 | -0.07 |

## Does it rank stocks?

| Order by | Average rank correlation | t over dates | 90% range |
|---|---|---|---|
| The target | -0.002 | -0.0 | -0.12 to +0.11 |
| Fair value | -0.007 | -0.1 | -0.12 to +0.10 |
| Earnings grow, multiple stays as it is | +0.032 | +0.7 | -0.06 to +0.12 |

| Fifth, by predicted return | Predicted (median) | Average return | Against all stocks that year | t |
|---|---|---|---|---|
| Lowest | -17% | +22% | +1% | +0.3 |
| 2 | -6% | +22% | +1% | +0.3 |
| 3 | +1% | +18% | -3% | -0.8 |
| 4 | +8% | +23% | +2% | +1.2 |
| Highest | +20% | +20% | -1% | -0.2 |

Highest less lowest fifth: -2% a year (t -0.3); by year -9%, -20%, +27%, -11%, +12%, +5%, +1%, -18%.

## Are the ranges honest?

| | Promised | Happened |
|---|---|---|
| Inside bad year to good year | 80% | 83% |
| Inside the middle half | 50% | 58% |
| Below the bad year | 10% | 6% |
| Above the good year | 10% | 11% |

| Chance of loss it gave | Cases | Average given | Fell |
|---|---|---|---|
| 0% to 20% | 23 | 13% | 30% |
| 20% to 35% | 126 | 30% | 37% |
| 35% to 50% | 526 | 43% | 39% |
| 50% to 65% | 386 | 56% | 42% |
| 65% to 100% | 126 | 74% | 52% |

## How much of the gap to the usual multiple remains after a year

The engine assumes 67%.

| Route | Measured | Range over dates | Pairs |
|---|---|---|---|
| P/E | 49% | 7% to 79% | 842 |
| EV/EBITDA | 57% | 6% to 91% | 988 |

## This-year forecast, made with no quarter reported and no guidance

| | Typical miss | Actual less forecast (median) |
|---|---|---|
| Revenue | 9% | +0% |
| EBITDA | 17% | +1% |
| Profit | 25% | -3% |

## Do the reported quarters help?

One date only, 30 November 2025, 159 stocks.

| | Error | Rank correlation |
|---|---|---|
| With two quarters | 0.202 | -0.16 |
| Without | 0.239 | -0.20 |

## Coverage

240 most traded NSE shares of late June 2018: 38 lenders and insurers are out of scope, 22 have no usable data today, 180 were run.

No data: HDFC, DHFL, RELCAPITAL, MINDTREE, HEXAWARE, BHARATFIN, IDFC, JPASSOCIAT, MANPASAND, TV18BRDCST, CASTROLIND, CAPF, EQUITAS, ORIENTBANK, IBVENTURES, DALMIABHA, ALBK, SYNDIBANK, PHILIPCARB, GSPL, ANDHRABANK, KWALITY.

Prices were compared with NSE's own files 1435 times. 84 were off by over 5%, mostly demergers and rights issues, and those stock-years are left out. With them in, the target's error is 0.258 and its rank correlation +0.000.
