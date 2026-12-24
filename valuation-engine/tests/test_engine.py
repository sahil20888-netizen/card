import copy, json, math, pathlib, sys, unittest
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from valuer import build, history, model, reading, report, screener, trend

CASE = json.loads((pathlib.Path(__file__).parents[1] / "examples" / "intellect.json").read_text())


class Calibration(unittest.TestCase):
    """The engine against the answers printed in the sample report. Tolerances are how close it really gets, so a drift in the
    arithmetic fails. Earnings power, the priced-in margin and the aspiration case are the loose ones."""
    @classmethod
    def setUpClass(cls):
        cls.r = model.value(copy.deepcopy(CASE))

    def test_printed_answers(self):
        r, t, f = self.r, self.r["target"], self.r["forward"]
        rows = [  # name, engine, printed, tolerance
            ("cost of equity", r["capital"]["ke"], .136, .005), ("revenue FY27", f[0]["revenue"], 3529, .01),
            ("revenue FY28", f[1]["revenue"], 4049, .01), ("revenue FY29", f[2]["revenue"], 4570, .01),
            ("EBITDA FY27", f[0]["ebitda"], 701, .01), ("EBITDA FY28", f[1]["ebitda"], 967, .02), ("EBITDA FY29", f[2]["ebitda"], 956, .02),
            ("EPS FY27", f[0]["eps"], 33.57, .01), ("EPS FY28", f[1]["eps"], 47.82, .02), ("EPS FY29", f[2]["eps"], 46.74, .02),
            ("EPS next 12 months", r["eps_ntm"], 44, .02), ("EBITDA next 12 months", r["ebitda_ntm"], 896, .02),
            ("P/E today", r["today"]["pe"], 13.7, .01), ("EV/EBITDA today", r["today"]["ev"], 8.7, .015),
            ("P/E route", r["routes"]["pe"]["value"], 938, .035), ("EV/EBITDA route", r["routes"]["ev"]["value"], 1046, .01),
            ("fair value", r["fair_value"], 992, .02), ("target", t["price"], 755, .015),
            ("target P/E leg", t["legs"]["pe"]["value"], 744, .02), ("target EV leg", t["legs"]["ev"]["value"], 771, .02),
            ("full reversion", t["full_reversion"], 1276, .02), ("bad year", t["p10"], 437, .05), ("good year", t["p90"], 1310, .05),
            ("needed a year on", t["needed"], 542, .005), ("per margin point", t["grid"]["per_point"], 33, .03),
            ("earnings power", r["earnings_power"], 220, .08), ("growth priced in", r["priced_in"]["growth"], .182, .10),
            ("margin priced in", r["priced_in"]["margin"], .186, .12), ("aspiration", r["aspiration"]["target"], 729, .07)]
        for name, got, want, tol in rows:
            if "-v" in sys.argv:
                print(f"{name:24s}{got:10.3f}{want:10.3f}{got/want-1:+8.1%}")
            with self.subTest(name):
                self.assertLess(abs(got / want - 1), tol)
        self.assertAlmostEqual(t["loss"], .14, delta=.03)


class Rules(unittest.TestCase):
    def setUp(self):
        self.c = copy.deepcopy(CASE)

    def test_zone_spans_the_mean_and_median_of_both_multiples(self):
        self.c["own_range"]["pe"]["mean"] = 33
        r = model.value(self.c)
        z = r["zone"]
        self.assertAlmostEqual(z["points"]["pe_mean"], 33 * r["eps_ex_cash"] + r["cash_per_share"])
        self.assertEqual((z["low"], z["high"]), (min(z["points"].values()), max(z["points"].values())))
        self.assertAlmostEqual(z["gap"], z["low"] / 483 - 1)
        for price, side in ((z["mid"], "inside"), (z["high"] * 1.3, "above")):
            y = model.value({**self.c, "price": price})["zone"]
            self.assertEqual(y["side"], side)
            self.assertAlmostEqual(y["high"], z["high"])        # the zone does not move with the price
        self.assertEqual([x["months"] for x in model.odds(z)], [12, 24, 36])
        self.assertIn("mean/median zone", report.render(r))

    def test_mean_ignores_wild_months(self):
        s = [(f"{2015 + i // 12}-{i % 12 + 1:02d}-28", 20.) for i in range(95)] + [("2023-01-28", 900.)] * 3
        self.assertLess(model.usual_multiple(s)["mean"], 21)

    def test_withheld_after_break(self):
        self.c["break_fy"] = 2027
        r = model.value(self.c)
        self.assertTrue(r["withheld"])
        self.assertNotIn("target", r)
        self.assertIn("No fair value", report.render(r))

    def test_thin_record_without_peers_is_withheld(self):
        self.c["own_range"] = {}
        self.assertTrue(model.value(self.c)["withheld"])

    def test_broker_uses_pe_only_and_ignores_unreviewed_cash(self):
        self.c["kind"] = "broker"
        self.c["balance"]["reviewed"] = False
        r = model.value(self.c)
        self.assertEqual((list(r["routes"]), r["cash_per_share"]), (["pe"], 0))

    def test_lender_and_stale_refused(self):
        with self.assertRaises(model.CannotValue):
            model.value({**self.c, "kind": "lender"})
        with self.assertRaises(model.CannotValue):
            model.value({**self.c, "valued_on": "2028-08-01"})

    def test_loss_maker_does_not_crash(self):
        for a in self.c["annual"]:
            a["ebitda"], a["pat"] = -50, -90
        for q in self.c["quarters"]:
            q["ebitda"] = -10
        self.c["reading"] = {}
        r = model.value(self.c)
        self.assertTrue(r["withheld"])
        report.render(r)

    def test_peers_count_at_six_and_weights_move_them(self):
        ps = [dict(symbol=f"P{i}", name=f"P{i}", pe=10 + i, ev_ebitda=8 + i) for i in range(6)]
        self.c["peers"] = ps
        r = model.value(self.c)
        self.assertTrue(r["peers"]["pe"]["counted"])
        self.assertAlmostEqual(r["peers"]["pe"]["median"], 12.5)
        self.assertEqual(r["routes"]["pe"]["own_weight"], .75)
        ps[5]["weight"] = 9
        self.assertEqual(model.value(self.c)["peers"]["pe"]["median"], 15)
        ps[0]["drop"] = True
        self.assertFalse(model.value(self.c)["peers"]["pe"]["counted"])

    def test_guidance_not_firm_or_undated_sets_nothing(self):
        for g in self.c["reading"]["guidance"]:
            g["firm"] = False
        self.assertEqual(model.value(self.c)["guidance_used"], [])

    def test_verdicts(self):
        v = lambda **k: model.verdict(k)
        self.assertEqual(v(promised=100, actual=96), "Hit")
        self.assertEqual(v(promised=100, actual=110), "Overachieved")
        self.assertEqual(v(promised=100, actual=90), "Missed")
        self.assertEqual(v(promised=100, actual=80), "Gross miss")
        self.assertEqual(v(promised=[.2, .25], actual=.217), "Hit")
        self.assertEqual(v(promised=800, actual=878, side="at_least"), "Hit")
        self.assertEqual(v(promised=800, actual=790, side="at_least"), "Missed")
        self.assertEqual(v(promised=100), "Still open")

    def test_quotes_are_checked(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / "call.txt").write_text("We remain committed to our guidance of achieving\n₹4,000 crore in revenue by FY28.")
            bad = reading.check(self.c, t)
        self.assertEqual(len(bad), 2)
        self.assertEqual([g["metric"] for g in model.value(self.c)["guidance_used"]], ["revenue"])


class Backtest(unittest.TestCase):
    def rec(self):
        import datetime as dt
        annual = [dict(fy=y, revenue=100 * 1.1 ** i, ebitda=20 * 1.1 ** i, depreciation=2, pbt=18 * 1.1 ** i, tax=4 * 1.1 ** i,
                       pat=14 * 1.1 ** i, equity=80, borrowings=5, cash=10, shares=10) for i, y in enumerate(range(2014, 2027))]
        ends = [(dt.date(y + m // 12, m % 12 + 1, 1) - dt.timedelta(days=1)).isoformat() for y in range(2014, 2027) for m in range(1, 13)]
        months = [(m, 20 * 1.008 ** i * (1 + .1 * ((i * 7) % 5 - 2))) for i, m in enumerate(ends) if "2014-04" <= m[:7] <= "2026-11"]
        return dict(symbol="X", now="X", events=[], months=months, company=dict(annual=annual, quarters=[], shares=10, minority_share=0))

    def test_nothing_after_the_date_changes_the_target(self):
        import datetime as dt
        from valuer import backtest
        a, b = self.rec(), self.rec()
        b["months"] = [(m, p if m <= "2021-06-30" else p * 9) for m, p in b["months"]]
        for y in b["company"]["annual"]:
            if y["fy"] > 2021:
                y.update(revenue=9, ebitda=1, pat=-50, cash=900)
        day = dt.date(2021, 6, 30)
        x, y = (model.value(backtest.as_of(r, day), dict(runs=200)) for r in (a, b))
        self.assertEqual(x["target"]["price"], y["target"]["price"])
        self.assertNotEqual(backtest.later_price(a, day), backtest.later_price(b, day))

    def test_scoring_knows_a_perfect_and_a_backward_forecast(self):
        import random
        from valuer import backtest
        g = random.Random(2)
        rows = []
        for y in range(2018, 2024):
            for i in range(50):
                r = math.exp(g.gauss(.1, .3))
                rows.append(dict(symbol=str(i), day=f"{y}-06-30", quarters=False, price=100, after=100 * r, target=100 * r, fair=100 / r, still=100,
                                 p10=60 * r, p25=80 * r, p75=120 * r, p90=150 * r, loss=.1 if r > 1 else .9))
        s = backtest.score(rows)
        self.assertEqual(s["error"]["target"], 0)
        self.assertAlmostEqual(min(s["ic"]["target"].values()), 1)
        self.assertAlmostEqual(max(s["ic"]["fair"].values()), -1)
        self.assertEqual([round(x[4], 2) for x in s["loss"]], [0, 1])
        self.assertGreater(s["fifths"][4]["excess"][0], .3)


class Log(unittest.TestCase):
    def e(self, sym="A", on="2026-01-10", logged=None, **k):
        return {**dict(symbol=sym, valued_on=on, price_date=on, logged=(logged or on) + "T10:00:00+00:00", price=100, target=120, p10=70, p25=90,
                       p75=150, p90=180, loss=.3, guidance=1, peers=True, price_warning=False), **k}

    def test_what_counts_is_fixed_in_advance(self):
        from valuer import log
        es = [self.e(target=110), self.e(target=120), self.e(on="2026-02-20"), self.e(on="2026-05-01"), self.e("B", logged="2026-06-01"),
              self.e("C", target=None), self.e("D", price_warning=True)]
        yes, no = log.sort_out(es)
        self.assertEqual([(x["symbol"], x["valued_on"], x["target"]) for x in yes], [("A", "2026-01-10", 120), ("A", "2026-05-01", 120)])
        self.assertEqual(len(no), 5)

    def test_scores_only_what_is_due_and_keeps_the_vanished_in_sight(self):
        import datetime as dt
        from valuer import log
        asked = {}

        def fetch(sym, start, day):
            asked.setdefault(sym, day.isoformat())      # the first call is the scoring one
            return {"A": 60, "B": 125, "W": 101, "GONE": None}[sym], None, []
        es = [self.e(), self.e("B", guidance=0), self.e("W", "2026-12-01"), self.e("GONE")]
        t = log.report(es, dt.date(2027, 2, 1), fetch)
        self.assertIn("4 logged: 2 scored, 1 waiting, 1 due but with no price, 0 not counted", t)
        self.assertEqual((asked["A"], asked["W"]), ("2027-01-10", "2027-02-01"))
        self.assertIn("| All | 2 | 0.367 |", t)
        self.assertIn("| 50% | 50% | 30% | 50% |", t)
        self.assertIn("Too few", t)
        self.assertIn("GONE, valued", t)

    def test_split_after_the_valuation_is_undone(self):
        import datetime as dt
        from unittest import mock
        from valuer import log
        with mock.patch.object(log.nse, "last_trading", return_value=(dt.date(2027, 1, 8), {"A": 26, "^NIFTY50": 1})), \
                mock.patch.object(log.nse, "adjusted_months", return_value=([("2026-01-31", 21), ("2026-12-31", 25)], [("2026-01-05", 2), ("2026-08-03", 5)])):
            got = log.price_on("A", dt.date(2026, 1, 9), dt.date(2027, 1, 10))
        self.assertEqual((got[0], got[2]), (130, [("2026-01-31", 105), ("2026-12-31", 125)]))
        e = self.e(zone_low=120, zone_high=140, zone_side="below")
        self.assertEqual(log.met(e, got[2]), "2026-12")
        self.assertEqual(log.met({**e, "zone_low": 130}, got[2]), "not yet")
        self.assertEqual(log.met({**e, "zone_side": "above", "zone_high": 110}, got[2]), "2026-01")

    def test_added_once_and_never_rewritten(self):
        import tempfile
        from valuer import log
        with tempfile.TemporaryDirectory() as t:
            p = pathlib.Path(t) / "x" / "v.jsonl"
            r = model.value(copy.deepcopy(CASE))
            self.assertTrue(log.add(r, p))
            first = p.read_text()
            self.assertIsNone(log.add(r, p))
            c = copy.deepcopy(CASE)
            c["price"] = 500
            log.add(model.value(c), p)
            self.assertTrue(p.read_text().startswith(first))
            self.assertEqual([x["price"] for x in log.read(p)], [483, 500])


class Data(unittest.TestCase):
    def test_split_and_bonus_put_on_todays_basis(self):
        y = lambda *s: [dict(fy=2022 + i, shares=x) for i, x in enumerate(s)]
        ev = [("2022-07-28", 10)]
        # Tata Steel on Screener's page: counts already at today's face value, so the split must not be applied again
        self.assertEqual(history.todays_basis(y(1221, 1221, 1247), ev, 1247), {2022: 1221, 2023: 1221, 2024: 1247})
        # the same split in raw counts, and a bonus, both show as a jump
        self.assertEqual(history.todays_basis(y(122.1, 1221), ev, 1247)[2022], 1221)
        self.assertEqual(history.todays_basis(y(676, 676), [("2023-10-28", 2)], 1352), {2022: 1352, 2023: 1352})
        # Bajaj Finserv, one day: a 5-for-1 split already in the counts and a 1-for-1 bonus that is not
        self.assertEqual(history.todays_basis(y(80, 159), [("2022-09-13", 5)], 160)[2022], 159)
        # a small share issue in the year of a split is not mistaken for a bonus
        self.assertEqual(history.todays_basis(y(100, 108), [("2022-09-01", 5)], 108)[2022], 100)

    def test_stage_and_beta(self):
        import datetime as dt, random
        g = random.Random(1)
        days = [(dt.date(2025, 1, 3) + dt.timedelta(weeks=i)).isoformat() for i in range(100)]
        ix, st = [100.], [100.]
        for _ in days[1:]:
            z = g.gauss(0, .005)
            ix.append(ix[-1] * (1 + z)); st.append(st[-1] * (1.005 + 1.5 * z))
        s = trend.stage(list(zip(days, st)), list(zip(days, ix)))
        self.assertEqual(s["stage"], 2)
        self.assertAlmostEqual(trend.beta(list(zip(days, st)), list(zip(days, ix))), 1 / 3 + 1, places=2)
        half = [(a, b / 2 if i >= 60 else b) for i, (a, b) in enumerate(zip(days, st))]
        self.assertAlmostEqual(trend.adjust(half)[0][1], st[0] / 2)

    def test_screener_excel(self):
        import datetime as dt, openpyxl, tempfile
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Data Sheet"
        D = [dt.datetime(y, 3, 31) for y in (2024, 2025, 2026)]
        for row in (["COMPANY NAME", "TEST LTD"], ["META"], ["Current Price", 200], ["Market Capitalization", 2000], ["PROFIT & LOSS"],
                    ["Report Date", *D], ["Sales", 100, 120, 150], ["Raw Material Cost", 40, 50, 60], ["Change in Inventory", 1, 1, 2],
                    ["Employee Cost", 20, 22, 25], ["Other Income", 2, 2, 3], ["Depreciation", 5, 5, 6], ["Interest", 1, 1, 1],
                    ["Profit before tax", 37, 45, 63], ["Tax", 9, 11, 16], ["Net profit", 28, 34, 47], ["Dividend Amount", 5, 5, 10],
                    ["Quarters"], ["Report Date", dt.datetime(2026, 6, 30)], ["Sales", 40], ["Operating Profit", 18], ["Net profit", 12],
                    ["BALANCE SHEET"], ["Report Date", *D], ["Equity Share Capital", 10, 10, 10], ["Reserves", 90, 120, 160],
                    ["Borrowings", 5, 5, 5], ["Cash & Bank", 20, 30, 45], ["Investments", 0, 0, 5], ["No. of Equity Shares", 1e8, 1e8, 1e8],
                    ["CASH FLOW:"], ["Report Date", *D], ["Cash from Operating Activity", 30, 35, 50]):
            ws.append(row)
        with tempfile.TemporaryDirectory() as t:
            wb.save(f"{t}/TEST.xlsx")
            c = screener.from_excel(f"{t}/TEST.xlsx", "TEST")
        a = c["annual"][-1]
        self.assertEqual((a["ebitda"], a["equity"], a["cash"], a["shares"], c["shares"], c["dps"]), (67, 170, 50, 10, 10, 1))
        self.assertEqual(c["quarters"][0]["end"], "2026-06-30")
        self.assertEqual(c["name"], "TEST LTD")


if __name__ == "__main__":
    unittest.main()
