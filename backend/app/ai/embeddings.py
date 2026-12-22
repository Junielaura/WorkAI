import logging

import httpx

from app.ai.base import EmbeddingProvider
from app.core.config import settings

logger = logging.getLogger(__name__)


class OllamaEmbeddingProvider:
    """Embeddings served by a local Ollama instance."""

    def __init__(self, host: str, model: str, dim: int) -> None:
        self._base_url = host.rstrip("/")
        self.model = model
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        with httpx.Client(base_url=self._base_url, timeout=10.0) as client:
            probe = client.get("/api/tags", timeout=2.0)
            probe.raise_for_status()
            for text in texts:
                response = client.post(
                    "/api/embeddings",
                    json={"model": self.model, "prompt": text},
                )
                response.raise_for_status()
                payload = response.json()
                vector = payload.get("embedding")
                if not isinstance(vector, list) or len(vector) != self.dim:
                    raise ValueError(
                        f"Unexpected embedding size: expected {self.dim}"
                    )
                vectors.append([float(value) for value in vector])
        return vectors


def get_embedding_provider() -> EmbeddingProvider:
    if settings.EMBEDDING_PROVIDER != "ollama":
        raise ValueError(f"Unsupported embedding provider: {settings.EMBEDDING_PROVIDER}")
    return OllamaEmbeddingProvider(
        host=settings.OLLAMA_HOST,
        model=settings.EMBEDDING_MODEL,
        dim=settings.EMBEDDING_DIM,
    )


def embed_texts(texts: list[str]) -> list[list[float]] | None:
    """Best-effort embedding generation.

    Returns ``None`` when embeddings are disabled or the provider is unreachable so
    ingestion can still succeed with lexical search as a fallback.
    """

    if not texts or not settings.EMBEDDINGS_ENABLED:
        return None
    try:
        return get_embedding_provider().embed(texts)
    except Exception as exc:  # noqa: BLE001 - provider errors must not break ingestion
        logger.warning("Embedding generation failed: %s", exc)
        return None


def embed_query(text: str) -> list[float] | None:
    if not settings.EMBEDDINGS_ENABLED:
        return None
    try:
        return get_embedding_provider().embed([text])[0]
    except Exception as exc:  # noqa: BLE001
        logger.warning("Query embedding failed: %s", exc)
        return None
