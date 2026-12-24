// Run: node --test trip/
const test = require('node:test'), assert = require('node:assert');
const E = require('./engine.js'), { CARDS } = require('./cards.js');
const by = (...ids) => ids.map(i => CARDS.find(c => c.id === i));
const trip = o => ({ people: 1, fares: {}, hotel: 0, tours: 0, visa: 0, abroad: 0, spread: true, ...o });
const near = (a, b) => assert.ok(Math.abs(a - b) < 0.6, `${a} is not ${b}`);

test('every card is well formed', () => {
  const ids = new Set();
  for (const c of CARDS) {
    assert.ok(!ids.has(c.id), c.id); ids.add(c.id);
    for (const k of ['fx', 'base', 'intl']) assert.ok(c[k] >= 0 && c[k] <= 5, c.id + ' ' + k);
    assert.ok(['bank', 'review'].includes(c.src) && c.url.startsWith('https://') && c.pv, c.id);
    for (const r of c.rules) { assert.ok(r.pct >= c.base, c.id); assert.ok(r.c.length && r.ch.length); if (r.cap) assert.ok(r.g && r.over != null, c.id); if (r.ch.includes('portal')) assert.ok(r.via, c.id); }
  }
});
test('SBI Cashback stops at 2,000 a statement', () => {
  near(E.plan(trip({ people: 2, fares: { airline: 23000 } }), by('sbi-cashback')).reward, 2000);
  near(E.plan(trip({ people: 1, fares: { airline: 23000 } }), by('sbi-cashback')).reward, 1150);
});
test('a new statement resets the cap', () => {
  const t = { people: 2, fares: { airline: 25000 }, hotel: 40000 };
  near(E.plan(trip(t), by('sbi-cashback')).reward, 4000);
  near(E.plan(trip({ ...t, spread: false }), by('sbi-cashback')).reward, 2000);
});
test('Eterna abroad: 3.75% back less 2.36% forex, then 0.75% past the cap', () => {
  const p = E.plan(trip({ abroad: 20000 }), by('bob-eterna')); near(p.reward, 750); near(p.fx, 472);
  near(E.plan(trip({ abroad: 50000 }), by('bob-eterna')).reward, 1250 + (50000 - 33333.33) * 0.0075);
});
test('SmartBuy cap limits only the extra points', () => near(E.plan(trip({ fares: { portal: 100000 } }), by('hdfc-dcb-metal')).reward, 3330 + 10000));
test('visa fees earn nothing and go to the lowest forex fee', () => {
  const p = E.plan(trip({ visa: 10000 }), by('bob-eterna', 'indusind-tiger')); assert.equal(p.groups[0].card.id, 'indusind-tiger'); near(p.reward, 0); near(p.fx, 177);
});
test('a cheaper fare beats a bigger reward', () => assert.equal(E.plan(trip({ fares: { airline: 20000, cleartrip: 23000 } }), by('hdfc-swiggy-blck')).groups[0].option.ch, 'airline'));
test('a card without a travel site cannot use a travel-site fare', () => assert.equal(E.plan(trip({ fares: { portal: 20000 } }), by('sbi-cashback')), null));
test('foreign spends earn nothing on Scapia, Kotak miles cards and HSBC Live+', () => { for (const c of by('scapia', 'kotak-solitaire', 'kotak-air-plus', 'hsbc-live-plus', 'rbl-world-safari')) assert.equal(c.intl, 0); });
test('the search matches trying every combination', () => {
  let seed = 7; const rnd = n => (seed = (seed * 16807) % 2147483647) % n;
  for (let k = 0; k < 400; k++) {
    const cards = Array.from({ length: 3 }, () => CARDS[rnd(CARDS.length)]);
    const t = trip({ people: 1 + rnd(4), fares: { airline: 15000 + rnd(9000), cleartrip: 15000 + rnd(9000), portal: rnd(2) ? 15000 + rnd(9000) : 0 }, hotel: rnd(60000), tours: rnd(30000), visa: rnd(9000), spread: !!rnd(2) });
    const sets = E.unitsOf(t).map(u => E.choices(cards, u)), total = sets.reduce((a, s) => a * s.length, 1); let best = Infinity;
    for (let n = 0; n < total; n++) { let x = n; best = Math.min(best, E.evaluate(sets, sets.map(s => { const d = x % s.length; x = (x - d) / s.length; return d; }))); }
    const p = E.plan(t, cards); assert.ok(p.net <= best + 1, `trip ${k}: ${p.net} against ${best}`);
  }
});
