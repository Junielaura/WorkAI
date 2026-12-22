import math

import pytest
from pydantic import ValidationError

from app.modules.capabilities.analysis import describe, linear_forecast
from app.modules.capabilities.schemas import SeriesRequest


def test_constant_series_has_flat_trend_and_full_r2() -> None:
    result = linear_forecast([5, 5, 5, 5], 2)
    assert result["trend"] == "flat"
    assert result["r2"] == 1.0
    assert result["forecast"] == [5.0, 5.0]


def test_linear_forecast_rejects_non_finite_values() -> None:
    with pytest.raises(ValueError):
        linear_forecast([1.0, math.inf], 1)
    with pytest.raises(ValueError):
        describe([1.0, math.nan])


def test_series_request_rejects_nan_and_infinity() -> None:
    with pytest.raises(ValidationError):
        SeriesRequest(values=[1.0, float("nan")])
    with pytest.raises(ValidationError):
        SeriesRequest(values=[1.0, float("inf")])
