"""Weinstein stages, Mansfield strength and beta from weekly closes."""
from statistics import mean

NAMES = {1: "basing", 2: "advancing", 3: "topping", 4: "declining"}


def adjust(rows, events=None):
    """Undo splits and bonuses: a one-week fall of 45% or more to a clean ratio is read as one."""
    out, f = [], 1.0
    for i in range(len(rows) - 1, -1, -1):
        out.append((rows[i][0], rows[i][1] * f))
        if i:
            r = rows[i][1] / rows[i - 1][1]
            if r < .55:
                clean = min((1/2, 2/5, 1/3, 1/4, 1/5, 1/10), key=lambda x: abs(r / x - 1))
                if abs(r / clean - 1) < .12:
                    f *= clean
                    if events is not None:
                        events.append((rows[i][0], round(1 / clean, 4)))
    return out[::-1]


def stage(stock, index):
    """stock, index: [(iso date, close)] by week, same dates."""
    ix = dict(index)
    rows = [(a, b) for a, b in adjust(stock) if a in ix]
    if len(rows) < 36:
        return None
    px = [b for _, b in rows]
    ma = [None] * 29 + [mean(px[i - 29:i + 1]) for i in range(29, len(px))]
    raw, prev = [], None
    for i in range(33, len(px)):
        slope = ma[i] / ma[i - 4] - 1
        if slope > .01 and px[i] > ma[i]:
            s = 2
        elif slope < -.01 and px[i] < ma[i]:
            s = 4
        else:
            s = {2: 3, 3: 3, 4: 1, 1: 1, None: 1 if px[i] < ma[i] else 3}[prev]
        raw.append(s)
        prev = s
    held, cur = [], raw[0]
    for i, s in enumerate(raw):
        if s != cur and i and raw[i - 1] == s:
            cur = s
        held.append(cur)
    since = len(held) - 1
    while since and held[since - 1] == held[-1]:
        since -= 1
    rs = [b / ix[a] for a, b in rows]
    n = min(52, len(rs))
    return dict(stage=held[-1], name=NAMES[held[-1]], this_week=raw[-1], since=rows[33 + since][0],
                weeks=len(held) - since, before=held[since - 1] if since else None, ma=ma[-1],
                vs_ma=px[-1] / ma[-1] - 1, strength=rs[-1] / mean(rs[-n:]) - 1,
                series=[(rows[i][0], px[i], ma[i], held[i - 33] if i >= 33 else None) for i in range(len(px))])


def beta(stock, index):
    """Weekly regression on the Nifty 50, pulled a third of the way to 1 (Blume)."""
    ix = dict(index)
    rows = [(b, ix[a]) for a, b in adjust(stock) if a in ix]
    if len(rows) < 52:
        return None
    x = [b[1] / a[1] - 1 for a, b in zip(rows, rows[1:])]
    y = [b[0] / a[0] - 1 for a, b in zip(rows, rows[1:])]
    mx, my = mean(x), mean(y)
    v = sum((a - mx) ** 2 for a in x)
    raw = sum((a - mx) * (b - my) for a, b in zip(x, y)) / v
    return max(.5, min(2, 1 / 3 + 2 / 3 * raw))
