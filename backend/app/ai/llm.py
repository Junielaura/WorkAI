import logging
import re
import time
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass
class LLMResult:
    text: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    @property
    def cost_estimate(self) -> float:
        prompt_cost = self.prompt_tokens / 1000 * settings.AI_COST_PER_1K_PROMPT
        completion_cost = (
            self.completion_tokens / 1000 * settings.AI_COST_PER_1K_COMPLETION
        )
        return round(prompt_cost + completion_cost, 6)


@runtime_checkable
class LLMProvider(Protocol):
    name: str
    model: str

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        context: list[str] | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        """Return a grounded answer for the given conversation."""


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


class OllamaChatProvider:
    """Chat completions served by a local Ollama instance."""

    name = "ollama"

    def __init__(self, host: str, model: str) -> None:
        self._base_url = host.rstrip("/")
        self.model = model

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        context: list[str] | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        payload: dict[str, object] = {
            "model": self.model,
            "messages": [
                {"role": message.role, "content": message.content}
                for message in messages
            ],
            "stream": False,
            "options": {
                "temperature": settings.LLM_TEMPERATURE,
                "num_predict": max_tokens or settings.LLM_MAX_TOKENS,
            },
        }
        if json_mode:
            payload["format"] = "json"
        started = time.perf_counter()
        with httpx.Client(base_url=self._base_url, timeout=120.0) as client:
            probe = client.get("/api/tags", timeout=3.0)
            probe.raise_for_status()
            response = client.post("/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()
        latency_ms = int((time.perf_counter() - started) * 1000)
        message = data.get("message") or {}
        text = str(message.get("content", "")).strip()
        if not text:
            raise ValueError("Empty completion from Ollama")
        prompt_text = "\n".join(message.content for message in messages)
        prompt_tokens = int(data.get("prompt_eval_count") or _estimate_tokens(prompt_text))
        completion_tokens = int(data.get("eval_count") or _estimate_tokens(text))
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
        )


class ExtractiveChatProvider:
    """Deterministic, offline provider used for tests and degraded mode.

    It never invents content: the answer is an explicit extract of the retrieved
    sources, which keeps the product honest when no generative model is available.
    """

    name = "extractive"
    model = "extractive-v1"

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        context: list[str] | None = None,
        max_tokens: int | None = None,
        json_mode: bool = False,
    ) -> LLMResult:
        started = time.perf_counter()
        prompt_text = "\n".join(message.content for message in messages)
        if not context:
            text = settings.ABSTAIN_MESSAGE
        else:
            extracts: list[str] = []
            for index, snippet in enumerate(context[:4], start=1):
                clean = re.sub(r"\s+", " ", snippet).strip()
                if len(clean) > 420:
                    clean = clean[:420].rsplit(" ", 1)[0] + "…"
                extracts.append(f"[{index}] {clean}")
            text = (
                "Synthèse extractive des sources disponibles :\n"
                + "\n".join(extracts)
                + "\n\nCes éléments proviennent directement des documents indexés ; "
                "aucune valeur n'est extrapolée."
            )
        latency_ms = int((time.perf_counter() - started) * 1000)
        return LLMResult(
            text=text,
            provider=self.name,
            model=self.model,
            prompt_tokens=_estimate_tokens(prompt_text),
            completion_tokens=_estimate_tokens(text),
            latency_ms=latency_ms,
        )


def get_llm_provider() -> LLMProvider:
    provider = settings.LLM_PROVIDER.lower()
    if provider == "ollama":
        return OllamaChatProvider(host=settings.OLLAMA_HOST, model=settings.LLM_MODEL)
    if provider == "extractive":
        return ExtractiveChatProvider()
    raise ValueError(f"Unsupported LLM provider: {settings.LLM_PROVIDER}")
