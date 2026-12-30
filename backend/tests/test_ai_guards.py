import pytest

from app.ai import guards
from app.ai.llm import LLMResult
from app.core.config import settings
from app.core.errors import ConcurrencyLimitError, RateLimitExceededError


@pytest.fixture(autouse=True)
def _reset_guards() -> None:
    guards.reset_guards()
    yield
    guards.reset_guards()


def test_rate_limit_blocks_repeated_ai_requests(monkeypatch) -> None:
    monkeypatch.setattr(settings, "AI_RATE_LIMIT_PER_MINUTE", 2)

    guards.enforce_ai_rate_limit("org-1", operation="assistant.chat")
    guards.enforce_ai_rate_limit("org-1", operation="assistant.chat")

    with pytest.raises(RateLimitExceededError) as excinfo:
        guards.enforce_ai_rate_limit("org-1", operation="assistant.chat")
    assert excinfo.value.status_code == 429
    assert excinfo.value.code == "rate_limit_exceeded"

    guards.enforce_ai_rate_limit("org-2", operation="assistant.chat")


def test_concurrency_slot_limits_parallel_ai_tasks(monkeypatch) -> None:
    monkeypatch.setattr(settings, "AI_MAX_CONCURRENT_TASKS_PER_ORG", 1)
    monkeypatch.setattr(settings, "AI_MAX_CONCURRENT_TASKS_GLOBAL", 10)

    with guards.ai_task_slot("org-1"):
        with pytest.raises(ConcurrencyLimitError):
            with guards.ai_task_slot("org-1"):
                pass
        with guards.ai_task_slot("org-2"):
            pass

    with guards.ai_task_slot("org-1"):
        pass


def test_global_concurrency_limit_applies_across_organizations(monkeypatch) -> None:
    monkeypatch.setattr(settings, "AI_MAX_CONCURRENT_TASKS_PER_ORG", 10)
    monkeypatch.setattr(settings, "AI_MAX_CONCURRENT_TASKS_GLOBAL", 1)

    with guards.ai_task_slot("org-1"):
        with pytest.raises(ConcurrencyLimitError):
            with guards.ai_task_slot("org-2"):
                pass


def test_task_model_routing_uses_exact_then_prefix(monkeypatch) -> None:
    monkeypatch.setattr(settings, "LLM_MODEL", "default-model")
    monkeypatch.setattr(
        settings,
        "AI_TASK_MODELS",
        {"cv": "cv-model", "assistant.chat": "chat-model"},
    )

    assert guards.resolve_task_model("assistant.chat") == "chat-model"
    assert guards.resolve_task_model("cv.translate") == "cv-model"
    assert guards.resolve_task_model("copilot.writer") == "default-model"
    assert guards.resolve_task_model(None) == "default-model"


def test_cache_roundtrip_and_disable(monkeypatch) -> None:
    monkeypatch.setattr(settings, "AI_CACHE_ENABLED", True)
    monkeypatch.setattr(settings, "AI_CACHE_TTL_SECONDS", 60)
    key = guards.build_cache_key("assistant.chat", "org", ["question"])
    assert key == guards.build_cache_key("assistant.chat", "org", ["question"])

    guards.cache_set(key, {"text": "réponse"})
    assert guards.cache_get(key) == {"text": "réponse"}

    monkeypatch.setattr(settings, "AI_CACHE_ENABLED", False)
    assert guards.cache_get(key) is None


def test_cached_llm_result_costs_nothing() -> None:
    result = LLMResult(
        text="réponse en cache",
        provider="fake",
        model="model",
        prompt_tokens=1000,
        completion_tokens=1000,
        latency_ms=10,
        cached=True,
    )
    assert result.cost_estimate == 0.0
