// Card facts for the trip planner. Read docs/TRIP-PLANNER.md before editing.
//
// All reward figures are rupees back per ₹100 (%), after applying the point value in `pv`.
//   fx      forex markup in %, before 18% GST. fxOk:false = we could not confirm it, so the usual 3.5% is assumed.
//   base    earn on ordinary spends in India, direct airline/hotel sites included
//   intl    earn on foreign-currency spends
//   rules   better rates: c = flight | hotel | tour, ch = booking channels
//           cap  most reward (₹) per statement for the group g, over = rate once the cap is reached
//           extra:true = the cap limits only the part above `over`
//   src     bank = the issuer's own page or terms; review = third-party pages only, or partly
//   open:false = not taking new applications, or by invitation
{
const OTA = ['cleartrip', 'mmt', 'ota'], WEB = ['airline', 'direct', ...OTA];
const CHECKED = '2026-12-24';
const H = 'https://www.hdfc.bank.in/credit-cards/', X = 'https://www.axis.bank.in/cards/credit-card/',
  I = 'https://www.icici.bank.in/personal-banking/cards/credit-card/', F = 'https://www.idfcfirst.bank.in/credit-card/',
  K = 'https://www.kotak.bank.in/en/personal-banking/cards/credit-cards/', N = 'https://www.indusind.bank.in/in/en/personal/cards/credit-card/',
  S = 'https://www.hsbc.bank.in/credit-cards/products/', M = 'https://www.americanexpress.com/in/credit-cards/';
const swiggy5 = { c: ['flight', 'hotel'], pct: 5, cap: 1500, g: 'five', over: 0 };
const idfc10 = [{ c: ['flight', 'hotel', 'tour'], ch: WEB, pct: 1.25 }];

const CARDS = [
  // HDFC Bank
  { id: 'hdfc-infinia', bank: 'HDFC', name: 'Infinia Metal', fee: 12500, waive: 1000000, open: false, fx: 2, base: 3.33, intl: 3.33, pv: '₹1 a point on SmartBuy travel', src: 'review', url: H + 'infinia-credit-card',
    rules: [{ c: ['flight'], ch: ['portal'], via: 'SmartBuy', pct: 16.67, cap: 15000, g: 'sb', over: 3.33, extra: true }, { c: ['hotel'], ch: ['portal'], via: 'SmartBuy', pct: 33.33, cap: 15000, g: 'sb', over: 3.33, extra: true }],
    note: 'Points are worth this much only when spent on SmartBuy flights and hotels.' },
  { id: 'hdfc-dcb-metal', bank: 'HDFC', name: 'Diners Club Black Metal', fee: 10000, waive: 800000, fx: 2, base: 3.33, intl: 3.33, pv: '₹1 a point on SmartBuy travel', src: 'review', url: H + 'diners-club-black-metal-edition-credit-card',
    rules: [{ c: ['flight'], ch: ['portal'], via: 'SmartBuy', pct: 16.67, cap: 10000, g: 'sb', over: 3.33, extra: true }, { c: ['hotel'], ch: ['portal'], via: 'SmartBuy', pct: 33.33, cap: 10000, g: 'sb', over: 3.33, extra: true }],
    note: 'Diners Club is refused by many shops abroad. Carry a Visa or Mastercard too.' },
  { id: 'hdfc-regalia-gold', bank: 'HDFC', name: 'Regalia Gold', fee: 2500, waive: 400000, fx: 2, base: 1.25, intl: 1.25, pv: '₹0.50 a point on SmartBuy travel', src: 'bank', url: H + 'regalia-gold-credit-card', rules: [],
    note: 'SmartBuy pays extra points on flights and hotels. Not counted here, because we could not confirm the monthly cap.' },
  { id: 'hdfc-diners-privilege', bank: 'HDFC', name: 'Diners Club Privilege', fee: 1000, waive: 300000, fx: 3.5, base: 1, intl: 1, pv: '₹0.50 a point on SmartBuy travel', src: 'bank', url: H + 'diners-privilege-credit-card', rules: [], note: 'SmartBuy extra points are not counted: cap not confirmed.' },
  { id: 'hdfc-millennia', bank: 'HDFC', name: 'Millennia', fee: 1000, waive: 100000, fx: 3.5, fxOk: false, base: 1, intl: 1, pv: 'cashback', src: 'bank', url: H + 'millennia-credit-card', rules: [], note: 'The 5% brands (Amazon, Swiggy, Uber and others) do not include travel sites.' },
  { id: 'hdfc-neu-infinity', bank: 'HDFC', name: 'Tata Neu Infinity', fee: 1499, waive: 300000, fx: 3.5, fxOk: false, base: 1.5, intl: 1.5, pv: '₹1 a NeuCoin', src: 'bank', url: H + 'tata-neu-infinity-hdfc-bank-credit-card', rules: [], note: 'NeuCoins must be claimed in the Tata Neu app.' },
  { id: 'hdfc-swiggy-ornge', bank: 'HDFC', name: 'Swiggy Ornge', fee: 500, fx: 3.5, fxOk: false, base: 1, intl: 1, pv: 'cashback', src: 'bank', url: H + 'swiggy-ornge-hdfc-bank-credit-card',
    rules: [{ ...swiggy5, ch: ['cleartrip'], coupon: 'CTSWHDFC' }, { ...swiggy5, ch: ['ota'] }],
    note: 'On Cleartrip, coupon CTSWHDFC also gives 6.35% off flights and 20% off hotels at once. Not counted here: check the price after the coupon. Free for life if you were moved from the old Swiggy card.' },
  { id: 'hdfc-swiggy-blck', bank: 'HDFC', name: 'Swiggy BLCK', fee: 1000, fx: 3.5, fxOk: false, base: 1, intl: 1, pv: 'cashback', src: 'bank', url: H + 'swiggy-blck-hdfc-bank-credit-card',
    rules: [{ ...swiggy5, ch: ['cleartrip'], coupon: 'CTSWHDFC' }, { ...swiggy5, ch: ['ota'] }],
    note: 'On Cleartrip, coupon CTSWHDFC also gives 6.35% off flights and 20% off hotels at once. Not counted here: check the price after the coupon.' },
  { id: 'hdfc-swiggy-old', bank: 'HDFC', name: 'Swiggy (original card)', fee: 500, waive: 200000, open: false, fx: 3.5, fxOk: false, base: 1, intl: 1, pv: 'cashback', src: 'review', url: H + 'swiggy-hdfc-bank-credit-card',
    rules: [{ ...swiggy5, ch: ['cleartrip'], coupon: 'CTSWHDFC' }], note: 'HDFC is moving holders to Swiggy Ornge. Check which card you now have.' },

  // SBI Card
  { id: 'sbi-cashback', bank: 'SBI Card', name: 'Cashback', fee: 999, waive: 200000, fx: 3.5, base: 1, intl: 1, pv: 'cashback', src: 'review', url: 'https://www.sbicard.com/en/personal/credit-cards/rewards/cashback-sbi-card.page',
    rules: [{ c: ['flight', 'hotel', 'tour'], ch: WEB, pct: 5, cap: 2000, g: 'online', over: 0 }],
    note: 'Some holders report getting nothing on certain flight bookings, depending on how the site codes the payment. Try a small booking first or ask SBI Card.' },
  { id: 'sbi-simplyclick', bank: 'SBI Card', name: 'SimplyCLICK', fee: 499, waive: 100000, fx: 3.5, base: 0.25, intl: 0.25, pv: '₹0.25 a point', src: 'review', url: 'https://www.sbicard.com/en/personal/credit-cards/shopping/simplyclick-sbi-card.page',
    rules: [{ c: ['flight', 'hotel'], ch: ['cleartrip'], pct: 2.5 }, { c: ['flight', 'hotel', 'tour'], ch: ['airline', 'direct', 'mmt', 'ota'], pct: 1.25 }], note: 'Monthly point caps apply; we could not confirm the current figure.' },
  { id: 'sbi-elite', bank: 'SBI Card', name: 'ELITE', fee: 4999, fx: 3.5, fxOk: false, base: 0.5, intl: 0.5, pv: '₹0.25 a point', src: 'review', url: 'https://www.sbicard.com/en/personal/credit-cards/lifestyle/sbi-card-elite.page', rules: [] },
  { id: 'sbi-prime', bank: 'SBI Card', name: 'PRIME', fee: 2999, waive: 300000, fx: 3.5, fxOk: false, base: 0.5, intl: 0.5, pv: '₹0.25 a point', src: 'review', url: 'https://www.sbicard.com/en/personal/credit-cards.page', rules: [] },

  // Axis Bank
  { id: 'axis-atlas', bank: 'Axis', name: 'Atlas', fee: 5000, open: false, fx: 3.5, base: 2, intl: 2, pv: '₹1 an EDGE Mile', src: 'bank', url: X + 'axis-bank-atlas-credit-card',
    rules: [{ c: ['flight'], ch: ['airline'], pct: 5 }, { c: ['hotel'], ch: ['direct'], pct: 5 }, { c: ['flight', 'hotel'], ch: ['portal'], via: 'Travel EDGE', pct: 5 }], note: 'Travel sites such as MakeMyTrip earn the lower 2%. Book with the airline or hotel directly.' },
  { id: 'axis-horizon', bank: 'Axis', name: 'Horizon', fee: 3000, fx: 3.5, base: 2, intl: 2, pv: '₹1 an EDGE Mile', src: 'bank', url: X + 'axis-horizon-credit-card',
    rules: [{ c: ['flight'], ch: ['airline'], pct: 5 }, { c: ['flight', 'hotel'], ch: ['portal'], via: 'Travel EDGE', pct: 5 }], note: 'Travel sites such as MakeMyTrip earn the lower 2%. Book on the airline’s own site.' },
  { id: 'axis-magnus', bank: 'Axis', name: 'Magnus', fee: 12500, waive: 2500000, fx: 3.5, fxOk: false, base: 1.2, intl: 1.2, pv: 'assumed ₹0.20 a point', src: 'bank', url: X + 'axis-bank-magnus-credit-card',
    rules: [{ c: ['flight', 'hotel'], ch: ['portal'], via: 'Travel EDGE', pct: 6 }], note: 'New terms start on 1 January 2027. Points can be worth more as airline miles.' },
  { id: 'axis-select', bank: 'Axis', name: 'Select', fee: 3000, waive: 800000, fx: 3.5, base: 1, intl: 1, pv: 'assumed ₹0.20 a point', src: 'bank', url: X + 'axis-bank-select-credit-card', rules: [] },
  { id: 'axis-ace', bank: 'Axis', name: 'ACE', fee: 499, waive: 200000, open: false, fx: 3.5, base: 1.5, intl: 1.5, pv: 'cashback', src: 'bank', url: X + 'axis-bank-ace-credit-card', rules: [] },
  { id: 'axis-flipkart', bank: 'Axis', name: 'Flipkart', fee: 500, waive: 350000, fx: 3.5, base: 1, intl: 1, pv: 'cashback', src: 'review', url: X + 'flipkart-axisbank-credit-card',
    rules: [{ c: ['flight', 'hotel'], ch: ['cleartrip'], pct: 5, cap: 4000, g: 'ct', over: 0 }], note: 'The Cleartrip cap is ₹4,000 per statement quarter, not per month.' },
  { id: 'scapia', bank: 'Scapia', name: 'Scapia (Axis, Federal or BOBCARD)', fee: 0, fx: 0, base: 2, intl: 0, pv: '5 coins = ₹1 in the Scapia app', src: 'review', url: X + 'scapia-axis-bank-credit-card',
    rules: [{ c: ['flight', 'hotel'], ch: ['portal'], via: 'Scapia app', pct: 4 }], note: 'No forex fee, but foreign spends earn no coins. The RuPay version earns 1% on daily spends, not 2%.' },

  // ICICI Bank
  { id: 'icici-mmt', bank: 'ICICI', name: 'MakeMyTrip', fee: 999, waive: 300000, fx: 0, base: 1, intl: 1, pv: 'myCash, spent on MakeMyTrip', src: 'bank', url: I + 'makemytrip/makemytrip-icici-credit-card',
    rules: [{ c: ['flight'], ch: ['mmt'], pct: 3 }, { c: ['hotel'], ch: ['mmt'], pct: 6 }] },
  { id: 'icici-amazon', bank: 'ICICI', name: 'Amazon Pay', fee: 0, fx: 1.99, base: 1, intl: 1, pv: '₹1 a point', src: 'bank', url: I + 'amazon-pay-credit-card', rules: [] },
  { id: 'icici-emeralde', bank: 'ICICI', name: 'Emeralde Private Metal', fee: 12499, waive: 1000000, open: false, fx: 2, base: 3, intl: 3, pv: 'up to ₹1 a point on travel', src: 'review', url: I + 'emeralde-private-metal-credit-card', rules: [], note: 'Sources give the forex markup as 1.5% or 2%. We use 2%.' },
  { id: 'icici-times-black', bank: 'ICICI', name: 'Times Black', fee: 20000, waive: 2500000, fx: 1.49, base: 2, intl: 2.5, pv: 'up to ₹1 a point', src: 'bank', url: I + 'times-black-icici-credit-card', rules: [], note: 'A point is worth only ₹0.40 against your statement.' },
  { id: 'icici-sapphiro', bank: 'ICICI', name: 'Sapphiro', fee: 3500, waive: 600000, fx: 3.5, fxOk: false, base: 0.5, intl: 1, pv: 'assumed ₹0.25 a point', src: 'bank', url: I + 'sapphiro-card', rules: [] },
  { id: 'icici-rubyx', bank: 'ICICI', name: 'Rubyx', fee: 2000, waive: 300000, fx: 3.5, fxOk: false, base: 0.5, intl: 1, pv: 'assumed ₹0.25 a point', src: 'bank', url: I + 'rubyx-credit-card', rules: [] },
  { id: 'icici-coral', bank: 'ICICI', name: 'Coral', fee: 500, waive: 150000, fx: 3.5, fxOk: false, base: 0.5, intl: 0.5, pv: 'assumed ₹0.25 a point', src: 'bank', url: I + 'coral-credit-card', rules: [] },

  // HSBC
  { id: 'hsbc-live-plus', bank: 'HSBC', name: 'Live+', fee: 999, waive: 200000, fx: 1.99, base: 1.5, intl: 0, pv: 'cashback', src: 'bank', url: S + 'live-plus/', rules: [], note: '10% back on dining, groceries and shopping in India, up to ₹1,200 a month: use it for shopping before the trip. Foreign spends earn nothing.' },
  { id: 'hsbc-travelone', bank: 'HSBC', name: 'TravelOne', fee: 4999, waive: 800000, fx: 3.5, fxOk: false, base: 1, intl: 2, pv: 'assumed ₹0.50 a point', src: 'bank', url: S + 'travelone/',
    rules: [{ c: ['flight'], ch: WEB, pct: 2 }, { c: ['hotel', 'tour'], ch: OTA, pct: 2 }], note: 'Sources give the forex markup as anything from 0.99% to 3.5%. We use 3.5%; check your card.' },
  { id: 'hsbc-premier', bank: 'HSBC', name: 'Premier', fee: 20000, open: false, fx: 0.99, base: 1.5, intl: 1.5, pv: 'assumed ₹0.50 a point', src: 'bank', url: S + 'premier/', rules: [], note: 'No yearly fee for qualified HSBC Premier customers.' },
  { id: 'hsbc-platinum', bank: 'HSBC', name: 'Visa Platinum', fee: 0, fx: 3.5, fxOk: false, base: 0.33, intl: 0.33, pv: 'assumed ₹0.25 a point', src: 'bank', url: S + 'visa-platinum/', rules: [] },

  // IDFC FIRST: zero forex markup on every card since September 2026
  { id: 'idfc-mayura', bank: 'IDFC FIRST', name: 'Mayura', fee: 5999, fx: 0, base: 1.67, intl: 1.67, pv: '₹0.50 a point on travel in the bank’s app', src: 'bank', url: F + 'metal-credit-card/mayura', rules: [], note: 'Spending above ₹20,000 in a statement earns double this in India. Not counted here.' },
  { id: 'idfc-ashva', bank: 'IDFC FIRST', name: 'Ashva', fee: 2999, fx: 0, base: 1.33, intl: 0.53, pv: '₹0.40 a point on travel in the bank’s app', src: 'bank', url: F + 'metal-credit-card/ashva', rules: [], note: 'The bank’s page gives both 2X and 5X for foreign spends. We use the lower one.' },
  { id: 'idfc-diamond-reserve', bank: 'IDFC FIRST', name: 'Diamond Reserve', fee: 3000, waive: 600000, fx: 0, base: 0.5, intl: 0.5, pv: 'assumed ₹0.25 a point', src: 'bank', url: F + 'diamond-reserve-credit-card', rules: [], note: 'Spending above ₹20,000 in a statement earns more. Not counted here.' },
  { id: 'idfc-wealth', bank: 'IDFC FIRST', name: 'FIRST Wealth', fee: 0, fx: 0, base: 0.375, intl: 1.25, pv: '₹0.25 a point', src: 'bank', url: F + 'wealth', rules: idfc10 },
  { id: 'idfc-select', bank: 'IDFC FIRST', name: 'FIRST Select', fee: 0, fx: 0, base: 0.375, intl: 1.25, pv: '₹0.25 a point', src: 'bank', url: F + 'select', rules: idfc10 },
  { id: 'idfc-millennia', bank: 'IDFC FIRST', name: 'FIRST Millennia', fee: 0, fx: 0, base: 0.375, intl: 1.25, pv: '₹0.25 a point', src: 'bank', url: F + 'millennia', rules: idfc10 },
  { id: 'idfc-classic', bank: 'IDFC FIRST', name: 'FIRST Classic', fee: 0, fx: 0, base: 0.375, intl: 1.25, pv: '₹0.25 a point', src: 'bank', url: F + 'classic', rules: idfc10 },
  { id: 'idfc-wow', bank: 'IDFC FIRST', name: 'FIRST WOW!', fee: 0, fx: 0, base: 0.5, intl: 0.5, pv: '₹0.25 a point', src: 'bank', url: F + 'wow', rules: [], note: 'Issued against a fixed deposit, so no income proof is needed.' },

  // Kotak
  { id: 'kotak-air-plus', bank: 'Kotak', name: 'Air+', fee: 3000, fx: 2, base: 2, intl: 0, pv: '₹1 an Air Mile on Kotak Unbox', src: 'bank', url: K + 'kotak-air-plus-credit-card.html',
    rules: [{ c: ['flight', 'hotel'], ch: ['portal'], via: 'Kotak Unbox', pct: 5, cap: 15000, g: 'unbox', over: 2 }], note: 'Foreign spends earn no miles.' },
  { id: 'kotak-solitaire', bank: 'Kotak', name: 'Solitaire', fee: 0, open: false, fx: 0, base: 3, intl: 0, pv: '₹1 an Air Mile on Kotak Unbox', src: 'bank', url: K + 'kotak-solitaire-credit-card.html',
    rules: [{ c: ['flight', 'hotel'], ch: ['portal'], via: 'Kotak Unbox', pct: 10, cap: 100000, g: 'unbox', over: 3 }], note: 'By invitation. No forex fee, but foreign spends earn no miles.' },
  { id: 'kotak-cashback-plus', bank: 'Kotak', name: 'Cashback+', fee: 750, waive: 200000, fx: 3.5, fxOk: false, base: 0.5, intl: 0.5, pv: 'cashback', src: 'bank', url: K + 'kotak-cashback-plus-credit-card.html', rules: [] },

  // IndusInd
  { id: 'indusind-tiger', bank: 'IndusInd', name: 'Tiger', fee: 0, fx: 1.5, base: 0.4, intl: 0.4, pv: '₹0.40 a point', src: 'bank', url: N + 'tiger-credit-card.html', rules: [], note: '2 lounge visits abroad a year through Priority Pass. Earns more after ₹1 lakh of yearly spending.' },
  { id: 'indusind-legend', bank: 'IndusInd', name: 'Legend', fee: null, fx: 1.8, base: 0.4, intl: 0.4, pv: 'assumed ₹0.40 a point', src: 'bank', url: N + 'legend-credit-card.html', rules: [], note: 'Weekend spends earn double.' },

  // Others
  { id: 'bob-eterna', bank: 'BOBCARD', name: 'Eterna', fee: 2499, waive: 250000, fx: 2, base: 0.75, intl: 3.75, intlCap: { cap: 1250, g: 'five', over: 0.75 }, pv: '₹0.25 a point', src: 'review', url: 'https://www.bobcard.co.in/credit-card-types/eterna',
    rules: [{ c: ['flight', 'hotel', 'tour'], ch: OTA, pct: 3.75, cap: 1250, g: 'five', over: 0.75 }], note: 'Use a travel site: booking directly with an airline or hotel earns only 0.75%. Supermarkets and fast food earn nothing.' },
  { id: 'rbl-world-safari', bank: 'RBL', name: 'World Safari', fee: 3000, fx: 0, base: 0.5, intl: 0, pv: 'assumed ₹0.25 a point', src: 'bank', url: 'https://www.rbl.bank.in/personal-banking/cards/credit-cards/world-safari-credit-card',
    rules: [{ c: ['flight', 'hotel', 'tour'], ch: WEB, pct: 1.25 }], note: 'No forex fee, but foreign spends earn no points.' },
  { id: 'au-ixigo', bank: 'AU', name: 'ixigo', fee: 0, fx: 0, base: 0.5, intl: 0.5, pv: 'assumed ₹0.20 a point', src: 'review', url: 'https://www.au.bank.in/', rules: [], note: 'Offers 10% off ixigo flights and hotels, up to ₹3,000 each. Not counted here: check the price after the offer.' },
  { id: 'au-zenith-plus', bank: 'AU', name: 'Zenith+', fee: 4999, waive: 800000, fx: 0.99, base: 1, intl: 1, pv: '₹1 a point', src: 'review', url: 'https://www.au.bank.in/', rules: [], note: 'Sources give the forex markup as 0% or 0.99%. We use 0.99%.' },
  { id: 'amex-platinum-travel', bank: 'Amex', name: 'Platinum Travel', fee: 5000, fx: 3.5, base: 0.6, intl: 0.6, pv: 'assumed ₹0.30 a point', src: 'review', url: M + 'platinum-travel-credit-card/', rules: [], note: 'Its value comes from yearly spending milestones, which are not counted here.' },
  { id: 'amex-mrcc', bank: 'Amex', name: 'Membership Rewards', fee: 4500, waive: 150000, fx: 3.5, base: 0.6, intl: 0.6, pv: 'assumed ₹0.30 a point', src: 'review', url: M + 'membership-rewards-card/', rules: [], note: 'Monthly bonus points are not counted here.' },
];
const out = { CARDS, CHECKED };
if (typeof module !== 'undefined') module.exports = out; else window.TripCards = out;
}
