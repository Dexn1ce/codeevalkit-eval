"""Reference candidate: complete implementation of the benchmark contract."""


def moving_average(values, window):
    """Return the average of each complete rolling window."""
    if isinstance(window, bool) or not isinstance(window, int) or window <= 0:
        raise ValueError("window must be a positive integer")
    if window > len(values):
        return []
    return [
        sum(float(value) for value in values[start : start + window]) / window
        for start in range(len(values) - window + 1)
    ]


def aggregate_by_category(records):
    """Sum transaction amounts by category, including negative refunds."""
    totals = {}
    for record in records:
        if "category" not in record or "amount" not in record:
            raise ValueError("each record requires category and amount")
        category = record["category"]
        amount = record["amount"]
        if isinstance(amount, bool) or not isinstance(amount, (int, float)):
            raise ValueError("amount must be numeric")
        totals[category] = totals.get(category, 0.0) + float(amount)
    return dict(sorted(totals.items()))
