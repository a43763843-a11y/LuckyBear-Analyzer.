"""Statistical engine for European roulette (single-zero wheel).
Descriptive analysis only: historical frequencies do not predict independent spins.
"""
from collections import Counter
from math import sqrt

WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30,
         8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7,
         28, 12, 35, 3, 26]
RED = {1,3,5,7,9,12,14,16,18,19,21,23,25,27,30,32,34,36}
BLACK = set(range(1, 37)) - RED

def validate_number(value):
    n = int(value)
    if str(value).strip() not in (str(n), f"+{n}") or not 0 <= n <= 36:
        raise ValueError("Номер должен быть целым числом от 0 до 36")
    return n

def color(n):
    n = validate_number(n)
    return "green" if n == 0 else ("red" if n in RED else "black")

def dozen(n):
    n = validate_number(n)
    return 0 if n == 0 else (n - 1) // 12 + 1

def column(n):
    n = validate_number(n)
    return 0 if n == 0 else ((n - 1) % 3) + 1

def wheel_neighbors(number, radius=2):
    """Return wheel neighbors in wheel order, centered on number."""
    n = validate_number(number)
    i = WHEEL.index(n)
    return [WHEEL[(i + d) % 37] for d in range(-radius, radius + 1)]

def analyze(numbers):
    values = [validate_number(n) for n in numbers]
    total = len(values)
    counts = Counter(values)
    expected = total / 37 if total else 0.0
    rows = []
    for n in range(37):
        observed = counts[n]
        z = ((observed - expected) / sqrt(total * (1/37) * (36/37))) if total else 0.0
        rows.append({"number": n, "count": observed,
                     "frequency_pct": observed / total * 100 if total else 0.0,
                     "z_score": z, "color": color(n)})
    rows.sort(key=lambda x: (-x["count"], x["number"]))
    reds = sum(color(n) == "red" for n in values)
    blacks = sum(color(n) == "black" for n in values)
    greens = total - reds - blacks
    dozens = [sum(dozen(n) == d for n in values) for d in (1,2,3)]
    columns = [sum(column(n) == c for n in values) for c in (1,2,3)]
    parity = {"even": sum(n != 0 and n % 2 == 0 for n in values),
              "odd": sum(n % 2 == 1 for n in values),
              "zero": greens}
    wheel_counts = Counter()
    for n in values:
        for near in wheel_neighbors(n, 2):
            wheel_counts[near] += 1
    wheel_rank = sorted(wheel_counts.items(), key=lambda x: (-x[1], x[0]))
    return {
        "total": total, "expected_per_number": expected, "rows": rows,
        "hot": rows[:5] if total else [], "cold": sorted(rows, key=lambda x:(x["count"], x["number"]))[:5] if total else [],
        "red": reds, "black": blacks, "green": greens,
        "dozens": dozens, "columns": columns, "parity": parity,
        "wheel_neighborhood_rank": wheel_rank[:10],
        "house_edge_pct": 2.70,
        "theoretical_single_number_pct": 100/37,
        "theoretical_red_black_pct": 18/37*100,
    }

def bankroll_summary(records):
    """Records contain stake and payout; payout is total returned incl. stake."""
    stake = sum(float(r.get("stake", 0) or 0) for r in records)
    payout = sum(float(r.get("payout", 0) or 0) for r in records)
    net = payout - stake
    return {"stake": stake, "payout": payout, "net": net,
            "roi_pct": (net / stake * 100) if stake else 0.0,
            "records": len(records)}


def backtest_strategies(numbers, unit_stake=1.0):
    """Historical flat-stake illustrations; not forward-looking recommendations."""
    values = [validate_number(n) for n in numbers]
    bets = {
        "Красное": lambda n: n in RED,
        "Чёрное": lambda n: n in BLACK,
        "Чёт": lambda n: n != 0 and n % 2 == 0,
        "Нечёт": lambda n: n % 2 == 1,
        "1-я дюжина": lambda n: 1 <= n <= 12,
        "2-я дюжина": lambda n: 13 <= n <= 24,
        "3-я дюжина": lambda n: 25 <= n <= 36,
        "1-я колонка": lambda n: n != 0 and (n - 1) % 3 == 0,
        "2-я колонка": lambda n: n != 0 and (n - 1) % 3 == 1,
        "3-я колонка": lambda n: n != 0 and (n - 1) % 3 == 2,
    }
    results = []
    for name, wins in bets.items():
        net = 0.0
        hits = 0
        for n in values:
            if wins(n):
                hits += 1
                # Even-money bets return 2x total; dozens/columns return 3x.
                gross_return = unit_stake * (2 if "дюжина" not in name and "колонка" not in name else 3)
                net += gross_return - unit_stake
            else:
                net -= unit_stake
        total = unit_stake * len(values)
        results.append({"strategy": name, "hits": hits, "spins": len(values),
                        "net": net, "roi_pct": net / total * 100 if total else 0.0})
    return results
