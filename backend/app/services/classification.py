"""Deterministic document classification.

The classifier is intentionally simple and explainable: it scores keyword
families in the extracted text and falls back to the file extension. It never
calls a language model, so the result is reproducible and testable.
"""

import re
from dataclasses import dataclass

DOCUMENT_TYPES = (
    "report",
    "invoice",
    "data_table",
    "meeting_notes",
    "administrative",
    "other",
)

_KEYWORDS: dict[str, tuple[str, ...]] = {
    "invoice": (
        "facture",
        "invoice",
        "total à payer",
        "montant ht",
        "tva",
        "échéance",
        "fournisseur",
        "règlement",
    ),
    "report": (
        "rapport",
        "report",
        "synthèse",
        "trimestriel",
        "mensuel",
        "analyse",
        "résultats",
        "indicateurs",
    ),
    "meeting_notes": (
        "compte rendu",
        "réunion",
        "meeting",
        "participants",
        "ordre du jour",
        "décisions",
        "actions à suivre",
    ),
    "administrative": (
        "contrat",
        "attestation",
        "formulaire",
        "procédure",
        "politique",
        "courrier",
        "administratif",
        "convention",
    ),
}


@dataclass(frozen=True)
class ClassificationResult:
    document_type: str
    confidence: float


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value.lower()).strip()


def classify(text: str, filename: str, extension: str) -> ClassificationResult:
    """Return the best matching document type and a bounded confidence score."""
    if extension in {".csv", ".xlsx"}:
        return ClassificationResult("data_table", 0.9)

    haystack = _normalize(f"{filename} {text[:8000]}")
    scores: dict[str, int] = {}
    for document_type, keywords in _KEYWORDS.items():
        score = sum(haystack.count(keyword) for keyword in keywords)
        if score:
            scores[document_type] = score

    if not scores:
        return ClassificationResult("other", 0.2)

    best_type = max(scores, key=lambda item: (scores[item], item))
    confidence = min(0.95, 0.35 + 0.10 * scores[best_type])
    return ClassificationResult(best_type, round(confidence, 2))
