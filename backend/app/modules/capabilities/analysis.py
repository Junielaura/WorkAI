"""Deterministic statistical helpers for predictions and the public sandbox."""

import math
from statistics import mean, median, pstdev


def _ensure_finite(values: list[float]) -> None:
    if not all(math.isfinite(value) for value in values):
        raise ValueError("Les valeurs doivent être finies (ni NaN ni infini).")


def linear_forecast(values: list[float], horizon: int) -> dict:
    _ensure_finite(values)
    n = len(values)
    if n < 2:
        raise ValueError("Au moins deux valeurs sont nécessaires.")
    xs = list(range(n))
    mean_x = mean(xs)
    mean_y = mean(values)
    denominator = sum((x - mean_x) ** 2 for x in xs)
    slope = (
        sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, values, strict=True))
        / denominator
        if denominator
        else 0.0
    )
    intercept = mean_y - slope * mean_x
    forecast = [round(intercept + slope * (n + step), 4) for step in range(horizon)]

    predicted = [intercept + slope * x for x in xs]
    ss_res = sum((y - p) ** 2 for y, p in zip(values, predicted, strict=True))
    ss_tot = sum((y - mean_y) ** 2 for y in values)
    r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
    if abs(slope) < 1e-9:
        trend = "flat"
    else:
        trend = "up" if slope > 0 else "down"
    return {
        "forecast": forecast,
        "slope": round(slope, 4),
        "intercept": round(intercept, 4),
        "r2": round(max(min(r2, 1.0), 0.0), 4),
        "trend": trend,
        "anomaly_indices": anomaly_indices(values),
    }


def anomaly_indices(values: list[float], threshold: float = 2.0) -> list[int]:
    if len(values) < 3:
        return []
    average = mean(values)
    deviation = pstdev(values)
    if deviation == 0:
        return []
    return [
        index
        for index, value in enumerate(values)
        if abs((value - average) / deviation) > threshold
    ]


def breakpoint_detection(values: list[float]) -> dict | None:
    """Detect a single breakpoint that divides values into two segments with different trends.

    Returns dict with breakpoint index, slopes of both segments, and RSS for each,
    or None if detection is not possible (too few data points).
    """
    n = len(values)
    if n < 3:
        return None

    best_delta = -1.0
    best = None

    for i in range(1, n - 1):  # breakpoint must leave at least 1 point on each side
        # Left segment: values[0:i+1] (indices 0..i)
        left = values[: i + 1]
        xs_left = list(range(len(left)))
        mean_xl = mean(xs_left)
        mean_yl = mean(left)
        denom_left = sum((x - mean_xl) ** 2 for x in xs_left)
        slope_left = (
            sum((x - mean_xl) * (y - mean_yl) for x, y in zip(xs_left, left, strict=True))
            / denom_left
            if denom_left
            else 0.0
        )

        # Right segment: values[i+1:n] (indices i+1..n-1)
        right = values[i + 1 :]
        n_right = len(right)
        if n_right < 2:
            continue
        xs_right = list(range(n_right))
        mean_xr = mean(xs_right)
        mean_yr = mean(right)
        denom_right = sum((x - mean_xr) ** 2 for x in xs_right)
        slope_right = (
            sum((x - mean_xr) * (y - mean_yr) for x, y in zip(xs_right, right, strict=True))
            / denom_right
            if denom_right
            else 0.0
        )

        delta = abs(slope_left - slope_right)
        if delta > best_delta:
            best_delta = delta
            best = {
                "breakpoint_index": i,
                "left_segment": {
                    "size": i + 1,
                    "slope": round(slope_left, 4),
                    "rss": round(
                        sum((y - (slope_left * x + (mean_yl - slope_left * mean_xl))) ** 2)
                        for x, y in zip(xs_left, left, strict=True)
                    ),
                },
                "right_segment": {
                    "size": n_right,
                    "slope": round(slope_right, 4),
                    "rss": round(
                        sum((y - (slope_right * x + (mean_yr - slope_right * mean_xr))) ** 2)
                        for x, y in zip(xs_right, right, strict=True)
                    ),
                },
                "slope_difference": round(delta, 4),
            }

    return best


def describe(values: list[float]) -> dict:
    _ensure_finite(values)
    return {
        "count": len(values),
        "sum": round(sum(values), 4),
        "mean": round(mean(values), 4),
        "median": round(median(values), 4),
        "min": min(values),
        "max": max(values),
        "std_dev": round(pstdev(values), 4) if len(values) > 1 else 0.0,
        "anomaly_indices": anomaly_indices(values),
    }


def zscore(values: list[float], index: int) -> float:
    if not 0 <= index < len(values):
        raise ValueError("Index hors limites.")
    deviation = pstdev(values)
    if deviation == 0:
        return 0.0
    return round((values[index] - mean(values)) / deviation, 4)


def clamp(values: list[float], lower: float, upper: float) -> list[float]:
    return [min(max(value, lower), upper) for value in values]


def geometric_growth(start: float, rate: float, periods: int) -> list[float]:
    return [round(start * math.pow(1 + rate, period), 4) for period in range(periods)]
