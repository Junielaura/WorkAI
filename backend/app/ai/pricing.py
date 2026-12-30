from __future__ import annotations

import math

from app.core.config import settings


def _price_map() -> dict[str, dict[str, float]]:
    raw = getattr(settings, "AI_MODEL_PRICES", {}) or {}
    return {
        str(key): {
            "prompt": float(value.get("prompt", 0.0)),
            "completion": float(value.get("completion", 0.0)),
        }
        for key, value in raw.items()
        if isinstance(value, dict)
    }


def model_prices(provider: str, model: str) -> tuple[float, float]:
    prices = _price_map().get(f"{provider}:{model}")
    if prices is None:
        prices = _price_map().get(f"{provider.lower()}:{model.lower()}")
    if prices is not None:
        return prices["prompt"], prices["completion"]
    return (
        float(settings.AI_COST_PER_1K_PROMPT),
        float(settings.AI_COST_PER_1K_COMPLETION),
    )


def llm_cost_eur(
    provider: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    prompt_price, completion_price = model_prices(provider, model)
    cost = (
        max(0, prompt_tokens) / 1000 * prompt_price
        + max(0, completion_tokens) / 1000 * completion_price
    )
    return round(cost, 6)


def estimate_llm_cost_eur(
    provider: str,
    model: str,
    *,
    prompt_tokens_est: int,
    max_tokens: int,
) -> float:
    return llm_cost_eur(provider, model, prompt_tokens_est, max_tokens)


def credits_for_cost(cost_eur: float) -> int:
    if cost_eur <= 0:
        return 0
    credit_value = float(getattr(settings, "CREDIT_EUR_VALUE", 0.01)) or 0.01
    return max(1, math.ceil(float(cost_eur) / credit_value - 1e-9))
