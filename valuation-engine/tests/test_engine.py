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


class Data(unittest.TestCase):
    def test_split_is_placed_at_the_month_it_shows(self):
        annual = [dict(fy=2025, shares=10), dict(fy=2026, shares=20)]
        months = [("2025-04-30", 100), ("2025-06-30", 104), ("2025-07-31", 51), ("2026-01-31", 55)]
        self.assertEqual(list(history.shares_by_month(annual, months, 20).values()), [10, 10, 20, 20])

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
