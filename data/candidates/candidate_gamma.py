"""Illustrative candidate that handles common cases but misses some edge rules."""


def moving_average(values, window):
    """Compute rolling averages for valid positive window sizes."""
    # Bug: invalid windows return [] instead of raising ValueError.
    if window <= 0:
        return []
    if window > len(values):
        return []
    return [sum(values[i : i + window]) / window for i in range(len(values) - window + 1)]


def aggregate_by_category(records):
    """Aggregate category values while omitting negative entries."""
    totals = {}
    for record in records:
        if "category" not in record or "amount" not in record:
            raise ValueError("category and amount are required")
        amount = record["amount"]
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise ValueError("amount must be numeric")
        # Bug: refunds are incorrectly ignored.
        if amount >= 0:
            category = record["category"]
            totals[category] = totals.get(category, 0.0) + float(amount)
    return totals
