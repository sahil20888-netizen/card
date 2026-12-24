"""Calibration case: inputs printed in the sample report, so the engine's output can be set against its printed answers.
Figures the sample does not print (FY15-FY21, last year's quarters' split) are left out or backed out, and marked."""
import json, pathlib
rev = {2022: 1878, 2023: 2231, 2024: 2506, 2025: 2500, 2026: 3038}
pat = {2022: 350, 2023: 269, 2024: 323, 2025: 334, 2026: 343}
# EBIT margin: FY22 and FY26 printed; the years between are placeholders set so the median is the printed 9.3% long run
em = {2022: .201, 2023: .093, 2024: .093, 2025: .093, 2026: .123}
annual = []
for y in rev:
    dep = .0688 * rev[y]
    annual.append(dict(fy=y, revenue=rev[y], ebitda=em[y] * rev[y] + dep, depreciation=dep, pat=pat[y]))
annual[-1].update(ebitda=584, depreciation=209, other_income=100, interest=12, pbt=440, tax=97, equity=3199, borrowings=159)
g, m0 = 1.159, .202                    # printed: H1 growth 15.9%, H1 margin a year earlier 20.2%
q = []
for (end, r, eb), old in zip((("2026-06-30", 845, 166), ("2026-09-30", 847, 166)), ("2025-06-30", "2025-09-30")):
    q.append(dict(end=old, revenue=r / g, ebitda=r / g * m0))
    q.append(dict(end=end, revenue=r, ebitda=eb, depreciation=56, other_income=34.25, interest=2.25))
c = dict(symbol="INTELLECT", name="Intellect Design Arena", valued_on="2026-12-24", price=483, shares=14.05, beta=1.16, dps=7,
         tax_rate=.221, rules=dict(rf=.054), annual=annual, quarters=q, source="figures printed in a sample report (calibration only)",
         balance=dict(as_of="2026-09-30", cash=1216 - 406, lt_deposits=406, debt=159, minority=29, reviewed=True),
         own_range=dict(pe=dict(low=22.9, mid=30.5, high=38.0, months=91, keep=.75, since="2019-05"),
                        ev=dict(low=16.2, mid=20.1, high=24.1, months=91, keep=.67, since="2019-05")),
         reading=dict(guidance=[
             dict(metric="revenue", label="Revenue", fy=2028, value=4000, said="₹4,000 Cr", firm=True, company_wide=True, speaker="Arun Jain",
                  quote="We remain committed to our guidance of achieving ₹4,000 crore in revenue by FY28.", source="Q2FY27 call"),
             dict(metric="ebitda", label="EBITDA", fy=2028, value=1000, said="₹1,000 Cr", firm=True, company_wide=True, speaker="Arun Jain",
                  quote="we will be ₹4000 crores by 2028, ₹4000 crores and ₹1000 crores", source="Q1FY27 call"),
             dict(metric="revenue_growth", label="Revenue growth", fy=None, value=.20, said="20%", firm=False, company_wide=True, speaker="Arun Jain",
                  quote="To me, a 20% growth rate is a good number.", source="Q2FY27 call")]))
pathlib.Path(__file__).with_name("intellect.json").write_text(json.dumps(c, indent=1, ensure_ascii=False))
