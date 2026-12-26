"""Illustrative candidate with an off-by-one bug and incomplete refund handling."""


def moving_average(values, window):
    if window <= 0:
        raise ValueError("window must be positive")
    # Bug: range omits the final valid window.
    return [sum(values[i : i + window]) / window for i in range(max(0, len(values) - window))]


def aggregate_by_category(records):
    totals = {}
    for record in records:
        amount = record.get("amount")
        category = record.get("category", "unknown")
        # Bug: negative refund amounts are dropped.
        if amount > 0:
            totals[category] = totals.get(category, 0.0) + float(amount)
    return totals
