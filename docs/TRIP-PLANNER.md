# Trip card planner

A static page in `trip/` that shows which credit card should pay for each part of a trip. No server, no accounts. A visitor's cards and prices stay in their own browser, and the page never asks for card numbers.

| File | What it holds |
|---|---|
| `trip/cards.js` | Card facts: fees, forex markup, reward rates, caps, source of each card |
| `trip/engine.js` | The calculation: best split across cards, caps, forex fee with GST |
| `trip/index.html` | The page |
| `trip/engine.test.js` | Checks. Run `node --test trip/` |

## Keeping the card facts right

Banks change terms often, so recheck every card at least once a month.

1. Open the card's `url` and compare the markup, rates, caps and fee.
2. Edit the card in `cards.js`. Rates are rupees back per ₹100 after applying the point value in `pv`.
3. Use `src: 'bank'` only when the main rates come from the bank's own page or terms. Otherwise use `'review'`.
4. If a forex markup can't be confirmed, use 3.5 with `fxOk: false`.
5. Update `CHECKED` once every card has been rechecked, then run the tests.

Take facts from banks' own pages. Comparison sites are useful for spotting changes, but don't copy their databases: CardAdvisor's terms, for example, forbid scraping at scale and reusing its content.

## What it assumes

- Visa fees earn nothing, because banks often treat them as government payments.
- After a cap, a card earns its lower rate, or nothing if the bank says so or the terms are unclear.
- Yearly fees of cards already held are ignored. Welcome gifts, milestones and instant discounts are not counted.
- One point value per card. Points can be worth more as airline miles.
- Flights fall in this statement. Hotels, tours and visa fees fall in the next one if the box is ticked. Spending abroad falls in a later one.

## Not built yet

- **Live fares.** Visitors type in the prices they see. Live prices need a fare provider's API and a server to hold its key.
- **Bank offers.** Weekly card discounts on travel sites are not tracked.
- **YES BANK.** Its site could not be read, so its cards are missing. BOBCARD, AU, SBI Card and Scapia also rely on review sites.
