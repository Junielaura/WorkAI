import re

_NUMBER_TOKEN_RE = re.compile(
    r"(?<![\w.,])\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?(?:\s*(?:%|€|\$|£))?"
)
_NUMBER_PART_RE = re.compile(r"\d+(?:[ \u00a0\u202f]\d{3})*(?:[.,]\d+)?")


def _canonical_tokens(raw: str) -> set[str]:
    match = _NUMBER_PART_RE.search(raw)
    if match is None:
        return set()
    compact = re.sub(r"[\s\u00a0\u202f]", "", match.group(0))
    variants = {compact.replace(",", ".")}
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", compact):
        variants.add(compact.replace(",", ""))
    return variants


def _numbers(text: str) -> list[tuple[str, set[str]]]:
    tokens: list[tuple[str, set[str]]] = []
    for match in _NUMBER_TOKEN_RE.finditer(text or ""):
        raw = match.group(0).strip()
        canonical = _canonical_tokens(raw)
        if canonical:
            tokens.append((raw, canonical))
    return tokens


def grounding_warnings(generated: str, source_corpus: str) -> list[str]:
    """Flag numeric claims in generated that are absent from the source corpus."""
    source_tokens: set[str] = set()
    for _, canonical in _numbers(source_corpus):
        source_tokens.update(canonical)

    warnings: list[str] = []
    seen: set[str] = set()
    for raw, canonical in _numbers(generated):
        if canonical & source_tokens:
            continue
        key = raw.lower()
        if key in seen:
            continue
        seen.add(key)
        warnings.append(
            f"Valeur chiffrée absente du contenu source : {raw} (risque d'invention)."
        )
    return warnings
