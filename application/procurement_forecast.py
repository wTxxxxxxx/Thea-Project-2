"""Backtest simple order-quantity forecasts on recurring office-supply lines."""

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from statistics import mean

from procurement_history import DATA, YEARS, read_lines

METHODS = {
    "recent": "Recent order volume",
    "seasonal": "Same months last year",
}


def estimate(values, start, horizon, method):
    if method == "recent":
        return sum(values[start - horizon:start])
    return sum(values[start - 12:start - 12 + horizon])


def errors(values, starts, horizon, method):
    return mean(abs(estimate(values, start, horizon, method) - sum(values[start:start + horizon]))
                for start in starts)


def forecast(values, horizon):
    validation = range(12, 24, horizon)
    testing = range(24, 36, horizon)
    selected = min(METHODS, key=lambda method: errors(values, validation, horizon, method))
    return {
        "horizon": horizon,
        "method": METHODS[selected],
        "quantity": estimate(values, 36, horizon, selected),
        "holdout_mae": errors(values, testing, horizon, selected),
        "recent_mae": errors(values, testing, horizon, "recent"),
        "holdout_windows": len(testing),
    }


@lru_cache(maxsize=1)
def office_forecasts():
    lines, _ = read_lines(DATA)
    series = defaultdict(lambda: [0.0] * 36)
    annual_costs = defaultdict(lambda: defaultdict(lambda: [Decimal(0), Decimal(0), 0]))
    for facts, departments in lines.values():
        date, code, label, description, _, quantity, unit, _, total = facts
        if len(departments) != 1 or not (description and unit):
            continue
        # The published commodity families cover paper, office equipment and art/writing supplies.
        if not code.startswith(("1411", "441", "6012")):
            continue
        try:
            qty = Decimal(quantity)
        except InvalidOperation:
            continue
        if not qty.is_finite() or qty <= 0:
            continue
        month = (int(date[:4]) - 2023) * 12 + int(date[5:7]) - 1
        key = (next(iter(departments)), code, description, unit)
        series[key][month] += float(qty)
        annual = annual_costs[key][date[:4]]
        try:
            amount = Decimal(total)
            if not amount.is_finite() or amount <= 0:
                raise InvalidOperation
        except InvalidOperation:
            annual[2] += 1
        else:
            annual[0] += amount
            annual[1] += qty

    results = []
    for (department, code, description, unit), values in series.items():
        active_months = sum(value > 0 for value in values[:24])
        if active_months < 12:
            continue
        costs = annual_costs[(department, code, description, unit)]
        unit_costs = {year: float(amount / quantity)
                      for year, (amount, quantity, invalid) in costs.items() if quantity and not invalid}
        results.append({
            "department": department, "code": code, "item": description, "unit": unit,
            "active_months": active_months, "results": [forecast(values, horizon) for horizon in (1, 3)],
            "unit_costs": unit_costs,
            "order_quantities": {year: sum(values[12 * index:12 * (index + 1)])
                                 for index, year in enumerate(YEARS)},
        })
    return sorted(results, key=lambda item: (item["department"], item["item"], item["unit"], item["code"]))
