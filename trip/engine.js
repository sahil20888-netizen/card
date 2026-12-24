// Works out which card should pay for what. No page code here, so it can be tested with node.
{
const GST = 1.18;
const CHANNELS = { airline: 'Airline’s own site', direct: 'Hotel’s own site', cleartrip: 'Cleartrip', mmt: 'MakeMyTrip', ota: 'ixigo, Yatra or EaseMyTrip', portal: 'Your card’s travel site' };
const HOTEL_CH = ['direct', 'cleartrip', 'mmt', 'ota', 'portal'], TOUR_CH = ['ota'];

// Every way one card can pay for one payment.
function options(card, u) {
  if (u.cat === 'visa') return [{ pct: 0, fx: card.fx, price: u.price }];
  if (u.cat === 'abroad') return [{ pct: card.intl, fx: card.fx, price: u.price, ...(card.intlCap || {}) }];
  const prices = u.prices || Object.fromEntries((u.cat === 'hotel' ? HOTEL_CH : TOUR_CH).map(c => [c, u.price]));
  const list = [];
  for (const [ch, price] of Object.entries(prices)) {
    if (!(price > 0)) continue;
    const rules = card.rules.filter(r => r.c.includes(u.cat) && r.ch.includes(ch));
    for (const r of rules) list.push({ ...r, ch, price, fx: 0 });
    if (!rules.length && ch !== 'portal') list.push({ pct: card.base, ch, price, fx: 0 });
  }
  return list;
}

// Reward for paying `price`, given what this cap group has already used.
function reward(o, used) {
  if (o.cap == null) return { amount: o.price * o.pct / 100, uses: 0 };
  const rate = (o.extra ? o.pct - o.over : o.pct) / 100;
  const full = Math.min(o.price, Math.max(0, o.cap - used) / rate);
  return { amount: (full * o.pct + (o.price - full) * o.over) / 100, uses: full * rate, capped: full < o.price - 0.5 };
}

// All worthwhile ways to pay for u. An option with no cap always costs the same, so only the cheapest of those can win,
// and a capped option is worth keeping only if it beats that one while its cap is still unused.
function choices(cards, u) {
  const all = [];
  cards.forEach(card => options(card, u).forEach(o => {
    const fx = o.price * o.fx * GST / 100, r = reward(o, 0);
    all.push({ card, o, fx, cost: o.price - r.amount + fx, key: o.g && [card.id, u.cycle, o.g].join('|') });
  }));
  const flat = all.filter(c => !c.key).sort((x, y) => x.cost - y.cost)[0];
  return [...(flat ? [flat] : []), ...all.filter(c => c.key && (!flat || c.cost < flat.cost - 1e-9)).sort((x, y) => x.cost - y.cost)];
}

function evaluate(sets, pick, detail) {
  const used = {}, rows = []; let net = 0;
  for (let i = 0; i < sets.length; i++) {
    const c = sets[i][pick[i]];
    if (!c.key) { net += c.cost; if (detail) rows.push({ ...c, r: reward(c.o, 0) }); continue; }
    const r = reward(c.o, used[c.key] || 0);
    used[c.key] = (used[c.key] || 0) + r.uses; net += c.o.price - r.amount + c.fx;
    if (detail) rows.push({ ...c, r });
  }
  return detail ? { net, rows } : net;
}

function search(sets) {
  const widest = Math.max(...sets.map(s => s.length)), n = sets.length; let best = null;
  for (let s = 0; s < Math.min(widest, 5); s++) {
    const p = sets.map(x => Math.min(s, x.length - 1)); let v = evaluate(sets, p), moved = true;
    const better = () => { const c = evaluate(sets, p); if (c < v - 1e-6) { v = c; return moved = true; } return false; };
    while (moved) {
      moved = false;
      for (let i = 0; i < n; i++) for (let k = 0; k < sets[i].length; k++) { const a = p[i]; if (a !== k) { p[i] = k; if (!better()) p[i] = a; } }
      if (moved) continue;
      for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) for (let k = 0; k < sets[i].length; k++) for (let m = 0; m < sets[j].length; m++) {
        const a = p[i], b = p[j]; if (a === k || b === m) continue;
        p[i] = k; p[j] = m; if (!better()) { p[i] = a; p[j] = b; }
      }
    }
    if (!best || v < best.v - 1e-6) best = { v, p };
  }
  return best;
}

const split = (n, total, make) => total > 0 ? Array.from({ length: n }, () => make(total / n)) : [];
function unitsOf(t) {
  const u = [], later = t.spread ? 2 : 1;
  if (Object.values(t.fares).some(p => p > 0)) for (let i = 0; i < t.people; i++) u.push({ cat: 'flight', prices: t.fares, cycle: 1 });
  u.push(...split(Math.max(1, Math.ceil(t.people / 2)), t.hotel, price => ({ cat: 'hotel', price, cycle: later })));
  u.push(...split(2, t.tours, price => ({ cat: 'tour', price, cycle: later })));
  u.push(...split(1, t.visa, price => ({ cat: 'visa', price, cycle: later })));
  u.push(...split(8, t.abroad, price => ({ cat: 'abroad', price, cycle: 3 })));
  return u;
}

// trip: { people, fares: {airline, cleartrip, mmt, ota, portal} per person, hotel, tours, visa, abroad, spread }
function plan(trip, cards) {
  const units = unitsOf(trip);
  if (!units.length || !cards.length) return null;
  const sets = units.map(u => choices(cards, u));
  if (sets.some(x => !x.length)) return null;      // no card can pay for something, e.g. only a card-site fare was entered
  const res = evaluate(sets, search(sets).p, true);
  const groups = new Map();
  res.rows.forEach((x, i) => {
    const u = units[i], k = [u.cat, x.card.id, x.o.ch || '', x.o.pct].join('|');
    const g = groups.get(k) || { cat: u.cat, cycle: u.cycle, card: x.card, option: x.o, n: 0, pay: 0, reward: 0, fx: 0, capped: false };
    g.n++; g.pay += x.o.price; g.reward += x.r.amount; g.fx += x.fx; g.capped ||= !!x.r.capped; groups.set(k, g);
  });
  const list = [...groups.values()], sum = f => list.reduce((a, g) => a + g[f], 0);
  // Comparison: same trip at the lowest fare entered, on a card with no rewards and a 3.5% forex fee.
  const open = Object.entries(trip.fares).filter(([c, p]) => c !== 'portal' && p > 0).map(e => e[1]);
  const fare = open.length ? Math.min(...open) : Math.max(0, trip.fares.portal || 0);
  const plain = fare * trip.people + trip.hotel + trip.tours + (trip.visa + trip.abroad) * (1 + 3.5 * GST / 100);
  return { groups: list, pay: sum('pay'), reward: sum('reward'), fx: sum('fx'), net: res.net, plain, saved: plain - res.net };
}

// Cost of one ticket on every card and channel, cheapest first, before any cap is shared.
function fareTable(trip, cards) {
  const rows = [];
  for (const card of cards) for (const o of options(card, { cat: 'flight', prices: trip.fares })) { const r = reward(o, 0); rows.push({ card, option: o, price: o.price, reward: r.amount, net: o.price - r.amount }); }
  return rows.sort((a, b) => a.net - b.net);
}
// Cards by true cost of foreign spending: reward minus forex fee, per ₹100.
const abroadTable = cards => cards.map(card => ({ card, fee: card.fx * GST, earn: card.intl, net: card.intl - card.fx * GST })).sort((a, b) => b.net - a.net);
// Which one extra card would help this trip most, after its first-year fee.
function suggest(trip, owned, all, now) {
  return all.filter(c => c.open !== false && c.fee != null && !owned.some(o => o.id === c.id)).map(card => {
    const p = plan(trip, [...owned, card]); if (!p) return null;
    const gain = now ? now.net - p.net : p.saved, fee = card.fee * GST; return { card, gain, fee, left: gain - fee };
  }).filter(s => s && s.left > 100).sort((a, b) => b.left - a.left).slice(0, 3);
}
const out = { CHANNELS, plan, fareTable, abroadTable, suggest, choices, evaluate, unitsOf };
if (typeof module !== 'undefined') module.exports = out; else window.TripEngine = out;
}
