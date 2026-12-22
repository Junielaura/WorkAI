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
