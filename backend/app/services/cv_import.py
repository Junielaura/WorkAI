"""Deterministic CV import parser (PDF/DOCX text), without any LLM or OCR."""

import re
import unicodedata

from app.modules.cv.schemas import (
    Basics,
    Certification,
    CustomSection,
    CustomSectionItem,
    Education,
    Experience,
    ImportResult,
    Interest,
    Language,
    ResumeContent,
    Skill,
)
from app.services.extraction import ExtractedBlock

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(\+?\d[\d \-().]{7,}\d)")
_LINKEDIN_RE = re.compile(r"https?://(?:[a-z]{2,3}\.)?linkedin\.com/[^\s)]+", re.I)
_URL_RE = re.compile(r"https?://[^\s)]+")
_LINKEDIN_BARE_RE = re.compile(r"\blinkedin\.com/in/[^\s)]+", re.I)
_WEBSITE_BARE_RE = re.compile(
    r"\b(?:www\.|github\.com/|gitlab\.com/|)[a-z0-9][a-z0-9.-]*\.[a-z]{2,}(?:/[^\s)]*)?", re.I
)
_DATE_RANGE_RE = re.compile(
    r"(?P<sy>(?:19|20)\d{2})(?:[-/](?P<sm>1[0-2]|0?[1-9]))?\s*(?:[-–—→>]|/)\s*"
    r"(?:(?P<ey>(?:19|20)\d{2})(?:[-/](?P<em>1[0-2]|0?[1-9]))?"
    r"|(?P<cur>présent|present|aujourd'hui|en cours|current))",
    re.I,
)
_SINGLE_DATE_RE = re.compile(r"((?:19|20)\d{2})(?:[-/](1[0-2]|0?[1-9]))?")

_MONTHS: dict[str, int] = {
    "janvier": 1,
    "janv": 1,
    "january": 1,
    "jan": 1,
    "février": 2,
    "fevrier": 2,
    "févr": 2,
    "fevr": 2,
    "february": 2,
    "feb": 2,
    "mars": 3,
    "march": 3,
    "mar": 3,
    "avril": 4,
    "avr": 4,
    "april": 4,
    "apr": 4,
    "mai": 5,
    "may": 5,
    "juin": 6,
    "june": 6,
    "jun": 6,
    "juillet": 7,
    "juil": 7,
    "july": 7,
    "jul": 7,
    "août": 8,
    "aout": 8,
    "august": 8,
    "aug": 8,
    "septembre": 9,
    "sept": 9,
    "september": 9,
    "sep": 9,
    "octobre": 10,
    "oct": 10,
    "october": 10,
    "novembre": 11,
    "nov": 11,
    "november": 11,
    "décembre": 12,
    "decembre": 12,
    "déc": 12,
    "dec": 12,
}
_MONTH_PATTERN = "|".join(sorted(_MONTHS, key=len, reverse=True))
_MONTH_DATE_RE = re.compile(rf"\b({_MONTH_PATTERN})\.?\s*((?:19|20)\d{{2}})\b", re.I)
_YEAR_MONTH_RE = re.compile(rf"\b((?:19|20)\d{{2}})\s+({_MONTH_PATTERN})\.?\b", re.I)
_BIRTH_RE = re.compile(
    r"(?:né\(?e?\)?\s*le|nee?\s+le|date\s+de\s+naissance|born(?:\s+on)?)"
    r"\s*[:\-]?\s*(\d{1,2}[./ -]\d{1,2}[./ -](?:19|20)\d{2}"
    r"|(?:19|20)\d{2}(?:[-/](?:0?[1-9]|1[0-2]))?)",
    re.I,
)
_NATIONALITY_RE = re.compile(
    r"(?:nationalité|nationalite|nationality)\s*[:\-]?\s*([^\n·|]{2,60})", re.I
)
_DRIVING_RE = re.compile(
    r"(?:permis(?:\s+de\s+conduire)?|driving\s+licen[cs]e)"
    r"\s*[:\-]?\s*([^\n·|]{1,40})",
    re.I,
)
_MARITAL_RE = re.compile(
    r"(?:situation\s+matrimoniale|état\s+matrimonial|etat\s+matrimonial|"
    r"marital\s+status)\s*[:\-]?\s*([^\n·|]{2,40})",
    re.I,
)
_POSTAL_RE = re.compile(r"\b(\d{4,6})\s+([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]{1,50})\b")
_CITY_COUNTRY_RE = re.compile(
    r"^([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]{1,50})\s*,\s*"
    r"([A-ZÀ-Ÿ][a-zà-ÿ]+(?:\s+[A-ZÀ-Ÿ][a-zà-ÿ]+){0,2}|"
    r"Royaume-Uni|United Kingdom|United States|UK|USA)$"
)


def _fold(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower().strip()


def _normalize_heading(value: str) -> str:
    text = value.replace("&", " et ")
    tokens = text.split()
    if (
        len(tokens) >= 3
        and all(len(token) == 1 for token in tokens if token.isalpha())
        and any(token.isalpha() for token in tokens)
    ):
        text = "".join(tokens)
    text = re.sub(r"[^0-9A-Za-zÀ-ÿ ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return _fold(text)


_RAW_SECTION_ALIASES: dict[str, str] = {
    "profil": "summary",
    "profil professionnel": "summary",
    "resume": "summary",
    "resume professionnel": "summary",
    "presentation": "summary",
    "a propos": "summary",
    "a propos de moi": "summary",
    "about": "summary",
    "about me": "summary",
    "summary": "summary",
    "objectif": "summary",
    "objectifs": "summary",
    "objectif professionnel": "summary",
    "accroche": "summary",
    "executive summary": "summary",
    "professional summary": "summary",
    "profil personnel": "summary",
    "présentation personnelle": "summary",
    "experience": "experiences",
    "experiences": "experiences",
    "experience professionnelle": "experiences",
    "experiences professionnelles": "experiences",
    "parcours professionnel": "experiences",
    "parcours": "experiences",
    "historique professionnel": "experiences",
    "emploi": "experiences",
    "emplois": "experiences",
    "professional experience": "experiences",
    "professional experiences": "experiences",
    "work experience": "experiences",
    "work experiences": "experiences",
    "employment history": "experiences",
    "formation": "education",
    "formations": "education",
    "formation et diplomes": "education",
    "diplomes": "education",
    "education": "education",
    "etudes": "education",
    "scolarite": "education",
    "parcours academique": "education",
    "formation continue": "education",
    "parcours scolaire": "education",
    "études et formations": "education",
    "academic background": "education",
    "competence": "skills",
    "competences": "skills",
    "competences techniques": "skills",
    "competences cles": "skills",
    "competence technique": "skills",
    "technical skills": "skills",
    "skills": "skills",
    "skill": "skills",
    "expertise": "skills",
    "expertise technique": "skills",
    "savoir-faire": "skills",
    "soft skills": "qualities",
    "outils": "skills",
    "technologies": "skills",
    "environnements techniques": "skills",
    "hard skills": "skills",
    "stack technique": "skills",
    "outils techniques": "skills",
    "it skills": "skills",
    "core competencies": "skills",
    "technical expertise": "skills",
    "environnement technique": "skills",
    "points forts": "qualities",
    "atouts": "qualities",
    "qualites": "qualities",
    "qualites personnelles": "qualities",
    "qualite": "qualities",
    "traits de caractere": "qualities",
    "personnalité": "qualities",
    "atouts personnels": "qualities",
    "strengths": "qualities",
    "langue": "languages",
    "langues": "languages",
    "langues etrangeres": "languages",
    "niveaux de langue": "languages",
    "language skills": "languages",
    "langues parlées": "languages",
    "language proficiency": "languages",
    "languages": "languages",
    "certification": "certifications",
    "certifications": "certifications",
    "certificats": "certifications",
    "licences et certifications": "certifications",
    "attestations": "certifications",
    "certifications et licences": "certifications",
    "certificates": "certifications",
    "centre d'interet": "interests",
    "centres d'interet": "interests",
    "centre d'interets": "interests",
    "centres d'interets": "interests",
    "loisirs": "interests",
    "loisirs et centres d'interet": "interests",
    "hobbies": "interests",
    "interets": "interests",
    "passe-temps": "interests",
    "passions": "interests",
    "activités": "interests",
    "formations et diplomes": "education",
    "vie professionnelle": "experiences",
    "experiences pro": "experiences",
    "experience pro": "experiences",
    "savoir etre": "qualities",
    "competences comportementales": "qualities",
    "competences informatiques": "skills",
    "outils et technologies": "skills",
    "langues et niveaux": "languages",
    "coordonnees": "basics",
    "contact": "basics",
    "etat civil": "basics",
    "informations personnelles": "basics",
}

_SECTION_ALIASES: dict[str, str] = {
    _normalize_heading(key): value for key, value in _RAW_SECTION_ALIASES.items()
}

_COMBINED_EDU_CERT_ALIASES = {"formation et certifications", "formations et certifications"}

_RAW_CUSTOM_ALIASES: dict[str, str] = {
    "projets": "Projets",
    "projet": "Projets",
    "projets personnels": "Projets",
    "realisations": "Réalisations",
    "projects": "Projets",
    "personal projects": "Projets",
    "benevolat": "Bénévolat",
    "volontariat": "Bénévolat",
    "volunteering": "Bénévolat",
    "references": "Références",
    "publications": "Publications",
    "prix et distinctions": "Prix et distinctions",
    "distinctions": "Prix et distinctions",
    "awards": "Prix et distinctions",
    "honours": "Prix et distinctions",
}

_CUSTOM_ALIASES: dict[str, str] = {
    _normalize_heading(key): value for key, value in _RAW_CUSTOM_ALIASES.items()
}

_SECTION_KEYS = (
    "basics",
    "summary",
    "experiences",
    "education",
    "skills",
    "languages",
    "certifications",
    "interests",
    "qualities",
)

_POSSESSIVE_HEADING_PREFIXES = {"mes", "mon", "ma", "my", "les", "des"}


_BULLET_CHARS = "•-–*"


def _clean(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _truncate(value: str, limit: int) -> str:
    return value.strip()[:limit]


def _section_key(line: str) -> tuple[str, str | None, str] | None:
    cleaned = re.sub(r"^[\s•\-–*\d.)]+", "", line).strip()
    remainder = ""
    if ":" in cleaned:
        head, _, tail = cleaned.partition(":")
        head_normalized = _normalize_heading(head)
        if (
            head_normalized in _SECTION_ALIASES
            or head_normalized in _CUSTOM_ALIASES
            or head_normalized in _COMBINED_EDU_CERT_ALIASES
        ):
            cleaned, remainder = head, tail.strip()
        else:
            # Titre possessif avec contenu inline (« MES COMPÉTENCES : … »).
            head_tokens = head_normalized.split()
            if head_tokens and head_tokens[0] in _POSSESSIVE_HEADING_PREFIXES:
                stripped = " ".join(head_tokens[1:])
                if stripped in _SECTION_ALIASES:
                    return _SECTION_ALIASES[stripped], None, tail.strip()
                if stripped in _CUSTOM_ALIASES:
                    return "custom", _CUSTOM_ALIASES[stripped], tail.strip()
                if stripped in _COMBINED_EDU_CERT_ALIASES:
                    return "combined", None, tail.strip()
    normalized = _normalize_heading(cleaned)
    if normalized in _SECTION_ALIASES:
        return _SECTION_ALIASES[normalized], None, remainder
    if normalized in _CUSTOM_ALIASES:
        return "custom", _CUSTOM_ALIASES[normalized], remainder
    normalized_tokens = normalized.split()
    stripped_normalized = ""
    if normalized_tokens and normalized_tokens[0] in _POSSESSIVE_HEADING_PREFIXES:
        stripped_normalized = " ".join(normalized_tokens[1:])
    if stripped_normalized in _SECTION_ALIASES:
        return _SECTION_ALIASES[stripped_normalized], None, remainder
    if stripped_normalized in _CUSTOM_ALIASES:
        return "custom", _CUSTOM_ALIASES[stripped_normalized], remainder
    if normalized in _COMBINED_EDU_CERT_ALIASES:
        return "combined", None, remainder
    if stripped_normalized in _COMBINED_EDU_CERT_ALIASES:
        return "combined", None, remainder
    # Préfixe d'alias (« EXPÉRIENCE PROFESSIONNELLE - Développeur chez Acme »).
    # Mapping mot normalisé -> index du token brut pour préserver le reste de ligne.
    # Candidats appliqués dans l'ordre : forme complète, puis forme sans le
    # token possessif initial (l'indice brut suit le découpage de la liste).
    raw_tokens = cleaned.split()
    word_token: list[tuple[str, int]] = []
    for idx, token in enumerate(raw_tokens):
        word_token.extend((word, idx) for word in _normalize_heading(token).split())
    words = [word for word, _ in word_token]
    candidates: list[tuple[list[str], list[tuple[str, int]]]] = [(words, word_token)]
    if stripped_normalized:
        candidates.append((words[1:], word_token[1:]))
    is_upper = cleaned.upper() == cleaned and any(ch.isalpha() for ch in cleaned)
    aliases = sorted(
        [*_SECTION_ALIASES, *_CUSTOM_ALIASES, *_COMBINED_EDU_CERT_ALIASES], key=len, reverse=True
    )
    for cand_words, cand_word_token in candidates:
        if not (1 < len(cand_words) <= 12):
            continue
        for alias in aliases:
            alias_words = alias.split()
            if cand_words[: len(alias_words)] == alias_words:
                last_token = cand_word_token[len(alias_words) - 1][1]
                rest_tokens = raw_tokens[last_token + 1 :]
                if not rest_tokens:
                    break
                remainder_raw = " ".join(rest_tokens)
                first_is_separator = (
                    _normalize_heading(rest_tokens[0]) == ""
                    and any(ch in rest_tokens[0] for ch in "-—–•|:")
                )
                if (
                    (first_is_separator or len(cand_words) <= 4 or is_upper)
                    and _normalize_heading(rest_tokens[0]) not in {"chez", "at"}
                ):
                    remainder_text = re.sub(r"^[\s\-—–•|:]+", "", remainder_raw).strip()
                    if alias in _COMBINED_EDU_CERT_ALIASES:
                        return "combined", None, remainder_text
                    if alias in _SECTION_ALIASES:
                        return _SECTION_ALIASES[alias], None, remainder_text
                    return "custom", _CUSTOM_ALIASES[alias], remainder_text
                break
            # Titre court en capitales se terminant par l'alias (« MES COMPÉTENCES »).
            if (
                len(cand_words) <= 3
                and cand_words[-len(alias_words) :] == alias_words
                and cleaned.upper() == cleaned
                and any(ch.isalpha() for ch in cleaned)
            ):
                if alias in _COMBINED_EDU_CERT_ALIASES:
                    return "combined", None, ""
                if alias in _SECTION_ALIASES:
                    return _SECTION_ALIASES[alias], None, ""
                return "custom", _CUSTOM_ALIASES[alias], ""
    return None


def _build_date(year: str, month: str | None) -> str:
    if month:
        return f"{year}-{int(month):02d}"
    return year


def _normalize_date_text(text: str) -> str:
    def _replace(match: re.Match[str]) -> str:
        return f"{match.group(2)}-{int(match.group(1)):02d}"

    def _replace_month(match: re.Match[str]) -> str:
        month = _MONTHS.get(match.group(1).lower().rstrip("."))
        return f"{match.group(2)}-{month:02d}" if month else match.group(0)

    def _replace_year_month(match: re.Match[str]) -> str:
        month = _MONTHS.get(match.group(2).lower().rstrip("."))
        return f"{match.group(1)}-{month:02d}" if month else match.group(0)

    normalized = re.sub(r"\b(0?[1-9]|1[0-2])/((?:19|20)\d{2})\b", _replace, text)
    normalized = _MONTH_DATE_RE.sub(_replace_month, normalized)
    return _YEAR_MONTH_RE.sub(_replace_year_month, normalized)


def _parse_dates(text: str) -> tuple[str | None, str | None, bool]:
    normalized = _normalize_date_text(text)
    range_match = _DATE_RANGE_RE.search(normalized)
    if range_match:
        start = _build_date(range_match.group("sy"), range_match.group("sm"))
        if range_match.group("cur"):
            return start, None, True
        end = _build_date(range_match.group("ey"), range_match.group("em"))
        return start, end, False
    single = _SINGLE_DATE_RE.search(normalized)
    if single:
        return _build_date(single.group(1), single.group(2)), None, False
    return None, None, False


def _strip_dates(text: str) -> str:
    normalized = _normalize_date_text(text)
    stripped = _DATE_RANGE_RE.sub(" ", normalized)
    stripped = _SINGLE_DATE_RE.sub(" ", stripped)
    return _clean(stripped).strip(" -–—|·")


def _has_date(text: str) -> bool:
    normalized = _normalize_date_text(text)
    return bool(_DATE_RANGE_RE.search(normalized) or _SINGLE_DATE_RE.search(normalized))


def _split_entry_heading(text: str) -> tuple[str, str, str]:
    parts = [part for part in re.split(r"\s[—–|·]\s|\s{2,}", text) if part.strip()]
    if len(parts) == 1 and ("," in parts[0] or " - " in parts[0]):
        comma_parts = [p.strip() for p in re.split(r",|\s-\s", parts[0]) if p.strip()]
        if 2 <= len(comma_parts) <= 3 and all(len(p) <= 60 for p in comma_parts):
            parts = comma_parts
    if not parts:
        return "", "", ""
    if len(parts) >= 3:
        return _clean(parts[0]), _clean(parts[1]), _clean(", ".join(parts[2:]))
    if len(parts) == 2:
        return _clean(parts[0]), _clean(parts[1]), ""
    match = re.match(r"^(.*?)\s+(?:chez|at)\s+(.+)$", parts[0], re.I)
    if match:
        return _clean(match.group(1)), _clean(match.group(2)), ""
    return _clean(parts[0]), "", ""


def _parse_birth_date(value: str) -> str | None:
    full = re.match(r"^(\d{1,2})[./ -](\d{1,2})[./ -]((?:19|20)\d{2})$", value)
    if full:
        return f"{full.group(3)}-{int(full.group(2)):02d}-{int(full.group(1)):02d}"
    partial = re.match(r"^((?:19|20)\d{2})(?:[-/](\d{1,2}))?$", value)
    if partial:
        return (
            f"{partial.group(1)}-{int(partial.group(2)):02d}"
            if partial.group(2)
            else partial.group(1)
        )
    return None


def _detail(match: re.Match[str] | None) -> str:
    if not match:
        return ""
    return _clean(match.group(1)).strip(" .,;:-")


def _is_meta_line(line: str) -> bool:
    return bool(
        _BIRTH_RE.search(line)
        or _NATIONALITY_RE.search(line)
        or _DRIVING_RE.search(line)
        or _MARITAL_RE.search(line)
        or _POSTAL_RE.search(line)
        or (len(line.strip()) <= 80 and _CITY_COUNTRY_RE.match(line.strip()))
    )


_NAME_PARTICLES = {"de", "du", "des", "van", "von", "der", "den", "ter", "la", "le", "bin", "ibn"}


def _looks_like_name(line: str) -> bool:
    value = line.strip()
    if not value or "@" in value or "http" in value.lower():
        return False
    if any(character.isdigit() for character in value):
        return False
    words = value.split()
    if not 1 <= len(words) <= 6 or len(value) > 80:
        return False
    capitalized = sum(1 for word in words if word[:1].isupper())
    return all(
        word[:1].isupper() or (_fold(word) in _NAME_PARTICLES and capitalized >= 2)
        for word in words
    )


def _split_items(lines: list[str], *, split_slash: bool = True) -> list[str]:
    joined = " ".join(lines)
    pattern = r"[,;•·|/]" if split_slash else r"[,;•·|]"
    parts = re.split(pattern, joined)
    return [item for item in (_clean(part) for part in parts) if item]


_LEVEL_WORDS: dict[str, int] = {
    "debutant": 1,
    "beginner": 1,
    "notions": 2,
    "elementaire": 2,
    "basic": 2,
    "basique": 2,
    "intermediaire": 3,
    "intermediate": 3,
    "conversationnel": 3,
    "courant": 4,
    "advanced": 4,
    "avance": 4,
    "confirme": 4,
    "professionnel": 4,
    "expert": 5,
    "bilingue": 5,
    "maternelle": 5,
    "langue maternelle": 5,
    "native": 5,
    "fluent": 5,
    "couramment": 4,
}


def _level_from_text(text: str) -> int | None:
    folded = _fold(text)
    for word, level in sorted(_LEVEL_WORDS.items(), key=lambda kv: -len(kv[0])):
        if word in folded:
            return level
    return None


def _parse_skill(item: str) -> Skill:
    name = item.strip()
    level = 3
    category = ""
    stars = name.count("★")
    if stars:
        level = max(1, min(5, stars))
    name = re.sub(r"[★☆●]+", " ", name)
    paren = re.search(r"\(([^)]+)\)\s*$", name)
    if paren:
        found = _level_from_text(paren.group(1))
        if found is not None:
            level = found
        name = name[: paren.start()].strip()
    cefr = re.search(r"\b([ABC][12])\s*$", name)
    if cefr:
        level = {"A1": 1, "A2": 2, "B1": 3, "B2": 4, "C1": 5, "C2": 5}[cefr.group(1)]
        name = name[: cefr.start()].strip()
    for separator in (" : ", ": ", " - ", " – ", " — "):
        if separator in name:
            left, right = name.split(separator, 1)
            found = _level_from_text(right) if len(right) <= 32 else None
            if found is not None and _fold(right) in _LEVEL_WORDS:
                level, name = found, left.strip()
            elif len(left) <= 32 and left.strip() and ":" in separator:
                category, name = _truncate(left.strip(), 128), right.strip()
            break
    name = _clean(name).strip(" .-—–")
    return Skill(name=_truncate(name, 128), level=level, category=category)


_LANGUAGE_PHRASES = sorted(
    [
        "langue maternelle",
        "maternelle",
        "bilingue",
        "couramment",
        "courant",
        "conversationnel",
        "elementaire",
        "débutant",
        "intermédiaire",
        "avancé",
        "professionnel",
        "technique",
        "notions",
        "basique",
        "native",
        "fluent",
        "advanced",
        "intermediate",
        "basic",
        "beginner",
    ],
    key=len,
    reverse=True,
)


def _parse_language(item: str) -> Language:
    text = item.strip()
    paren = re.search(r"\(([^)]+)\)\s*$", text)
    if paren:
        # « Anglais : courant (TOEIC 850) » : le segment avant la parenthèse peut
        # contenir un niveau redondant ; ne garder que le nom avant le séparateur.
        raw_name = text[: paren.start()].strip(" -–—")
        name_part = re.split(r"\s*[:\-–—]\s*", raw_name, maxsplit=1)[0]
        return Language(
            name=_truncate(name_part.strip(), 128),
            level=_truncate(paren.group(1).strip(), 32),
        )
    cefr = re.search(r"\b([ABC][12])\b", text)
    if cefr:
        return Language(
            name=_truncate(_clean(text[: cefr.start()]).strip(" -–—"), 128), level=cefr.group(1)
        )
    folded = _fold(text)
    for phrase in _LANGUAGE_PHRASES:
        if _fold(phrase) in folded:
            cleaned = re.sub(phrase, "", text, count=1, flags=re.I | re.UNICODE)
            # Accented variants may miss re.I; fall back to prefix split.
            name = _clean(cleaned).strip(" -–—:") or text
            if name == text:
                idx = folded.find(_fold(phrase))
                name = _clean(text[:idx]).strip(" -–—:") or text
            return Language(name=_truncate(name, 128), level=_truncate(phrase.capitalize(), 32))
    match = re.match(r"^(.*?)\s*[:\-–—]\s*(.+)$", text)
    if match and len(match.group(2)) <= 32:
        return Language(
            name=_truncate(match.group(1).strip(), 128), level=_truncate(match.group(2).strip(), 32)
        )
    return Language(name=_truncate(text, 128), level="")


def _parse_certification(item: str) -> Certification:
    url_match = _URL_RE.search(item) or _WEBSITE_BARE_RE.search(item)
    url = url_match.group(0) if url_match else ""
    start, _, _ = _parse_dates(item)
    stripped = _strip_dates(item)
    title, rest, _loc = _split_entry_heading(stripped)
    name = (title or stripped).strip(" ,—–-")
    issuer = rest.strip(" ,—–-")
    if url and ("://" in url or "/" in url):
        # Retirer l'URL des champs texte si elle y subsiste. Un domaine nu
        # (« Scrum.org ») identique à l'émetteur n'est pas retiré : il fait
        # office d'émetteur et seul le champ url le reprend.
        name = _clean(name.replace(url, " ")).strip(" ,—–-")
        issuer = _clean(issuer.replace(url, " ")).strip(" ,—–-")
    stripped_clean = _clean(re.sub(r"\(\s*\)", " ", name))
    return Certification(
        name=_truncate(stripped_clean, 255),
        issuer=_truncate(issuer, 255),
        date=start,
        url=_truncate(url, 255),
    )


def _new_entry(title: str, company: str, location: str, start, end, current_flag) -> dict:
    return {
        "title": title,
        "company": company,
        "location": location,
        "start_date": start,
        "end_date": end,
        "current": current_flag,
        "description": "",
        "achievements": [],
    }


def _is_new_entry(
    stripped: str,
    has_date: bool,
    current: dict | None,
    lines: list[str] | None = None,
    index: int | None = None,
) -> bool:
    if current is None:
        return True
    if not current["title"] and not current["company"]:
        return True
    if not current["company"]:
        return False
    if has_date and current["start_date"] and stripped and len(stripped) <= 200:
        return True
    parts = [part for part in re.split(r"\s[—–|·]\s|\s{2,}", stripped) if part.strip()]
    if (
        current["start_date"]
        and len(parts) >= 2
        and len(stripped) <= 80
        and not stripped.endswith((".", ",", ";", ":"))
    ):
        # Corroborer par la ligne suivante non vide (datée), comme
        # _looks_like_bare_title : évite les entrées fantômes depuis une
        # ligne de prose contenant un séparateur.
        if lines is None or index is None:
            return True
        following = next((line.strip() for line in lines[index + 1 :] if line.strip()), "")
        if following and _has_date(following):
            return True
    if len(parts) >= 2 and (current["achievements"] or current["description"]):
        return True
    return len(parts) >= 3


def _looks_like_bare_title(line: str, lines: list[str], index: int, current: dict | None) -> bool:
    if current is None or not (
        current["achievements"] or current["description"] or current["start_date"]
    ):
        return False
    if len(line) > 80 or line.endswith((".", ",", ";", ":")):
        return False
    for following in lines[index + 1 :]:
        following = following.strip()
        if not following:
            continue
        if _has_date(following):
            return True
        parts = [part for part in re.split(r"\s[—–|·]\s", following) if part.strip()]
        return len(parts) >= 2 and len(following) <= 120
    return False


def _parse_entries(lines: list[str]) -> list[dict]:
    entries: list[dict] = []
    current: dict | None = None
    for index, raw in enumerate(lines):
        line = raw.strip()
        if not line:
            current = None
            continue
        if line[0] in _BULLET_CHARS and current is not None:
            current["achievements"].append(_clean(line.lstrip(_BULLET_CHARS + " ")))
            continue
        start, end, is_current = _parse_dates(line)
        stripped = _strip_dates(line)
        if _has_date(line) and not stripped:
            if current is not None and not current["start_date"]:
                current["start_date"] = start
                current["end_date"] = end
                current["current"] = is_current
            continue
        if _is_new_entry(
            stripped, _has_date(line), current, lines, index
        ) or _looks_like_bare_title(
            stripped, lines, index, current
        ):
            title, company, location = _split_entry_heading(stripped)
            current = _new_entry(title, company, location, start, end, is_current)
            entries.append(current)
        elif current is not None and not current["company"]:
            heading_parts = _split_entry_heading(stripped)
            current["company"] = heading_parts[0] or stripped
            current["location"] = _clean(", ".join(part for part in heading_parts[1:] if part))
            if not current["start_date"]:
                current["start_date"] = start
                current["end_date"] = end
                current["current"] = is_current
        elif current is not None:
            if (
                not current["location"]
                and not current["description"]
                and not current["achievements"]
                and len(stripped) <= 80
            ):
                current["location"] = stripped
                if not current["start_date"]:
                    current["start_date"] = start
                    current["end_date"] = end
                    current["current"] = is_current
            else:
                current["description"] = _clean(f"{current['description']} {line}")
    return entries


_DEGREE_KEYWORDS: tuple[str, ...] = (
    "master",
    "licence",
    "bachelor",
    "bts",
    "dut",
    "bac",
    "baccalaureat",
    "doctorat",
    "phd",
    "mba",
    "diplome",
    "ingenieur",
    "ecole",
    "universite",
    "lycee",
    "cap",
    "bep",
)

_LANGUAGE_NAMES: tuple[str, ...] = (
    "francais",
    "anglais",
    "espagnol",
    "allemand",
    "italien",
    "portugais",
    "arabe",
    "chinois",
    "japonais",
    "russe",
    "neerlandais",
    "turc",
    "english",
    "french",
    "spanish",
    "german",
    "italian",
)

_TECH_RE = re.compile(
    r"\b(?:python|sql|java|javascript|typescript|react|node(?:\.js)?|excel|word|"
    r"powerpoint|photoshop|indesign|illustrator|figma|docker|kubernetes|git|aws|"
    r"azure|gcp|linux|html|css|php|c\+\+|c#|sas|tableau|dbt|spark|hadoop|mongodb|"
    r"postgresql|mysql|power\s?bi)\b",
    re.I,
)


def _contact_or_meta(line: str) -> bool:
    if _has_date(line) and not _strip_dates(line):
        return False
    return bool(
        _EMAIL_RE.search(line)
        or _PHONE_RE.search(line)
        or _URL_RE.search(line)
        or _LINKEDIN_BARE_RE.search(line)
        or _is_meta_line(line)
    )


def _is_language_line(line: str, folded: str) -> bool:
    if not any(name in folded for name in _LANGUAGE_NAMES):
        return False
    return "(" in line or ":" in line or _level_from_text(folded) is not None


def _is_skill_line(line: str, folded: str) -> bool:
    if line.count(",") >= 2:
        return True
    if not _TECH_RE.search(line):
        return False
    return len(line) <= 80 and len(folded.split()) <= 12


def _infer_content(
    lines: list[str],
) -> tuple[list[str], list[dict], list[dict], list[str], list[str]]:
    items = [line.strip() for line in lines if line.strip()]
    summary_lines: list[str] = []
    skill_lines: list[str] = []
    language_lines: list[str] = []
    remaining: list[str] = []
    for line in items:
        folded = _fold(line)
        if _contact_or_meta(line):
            continue
        if _is_language_line(line, folded):
            language_lines.append(line)
        elif _is_skill_line(line, folded):
            skill_lines.append(line)
        else:
            remaining.append(line)

    experience_entries: list[dict] = []
    education_entries: list[dict] = []
    first_date = next((index for index, line in enumerate(remaining) if _has_date(line)), None)
    if first_date is None:
        summary_lines.extend(remaining)
    else:
        start = max(first_date - 1, 0)
        summary_lines.extend(remaining[:start])
        for entry in _parse_entries(remaining[start:]):
            if any(keyword in _fold(entry["title"]) for keyword in _DEGREE_KEYWORDS):
                education_entries.append(entry)
            else:
                experience_entries.append(entry)
    return summary_lines, experience_entries, education_entries, skill_lines, language_lines


def _entry_lines(entry: dict) -> list[str]:
    """Reconstruit des lignes texte depuis une entrée parsée (anti-perte de contenu)."""
    heading = " — ".join(
        part for part in (entry["title"], entry["company"], entry["location"]) if part
    )
    if entry["start_date"] and entry["end_date"]:
        dates = f"{entry['start_date']} – {entry['end_date']}"
    elif entry["current"] and entry["start_date"]:
        dates = f"{entry['start_date']} – Présent"
    elif entry["start_date"]:
        dates = entry["start_date"]
    else:
        dates = ""
    lines: list[str] = []
    if heading or dates:
        lines.append(" ".join(part for part in (heading, f"({dates})" if dates else "") if part))
    if entry["description"]:
        lines.append(entry["description"])
    lines.extend(f"- {note}" for note in entry["achievements"] if note)
    return lines


def parse_resume(blocks: list[ExtractedBlock]) -> ImportResult:
    text = "\n".join(block.text for block in blocks)
    lines = [line for raw in text.splitlines() for line in [raw.strip()]]
    warnings: list[str] = []

    sections: dict[str, list[str]] = {key: [] for key in _SECTION_KEYS}
    custom_raw: dict[str, list[str]] = {}
    combined_lines: list[str] = []
    combined_certifications: list[dict] = []
    header_lines: list[str] = []
    current: str | None = None
    current_custom: str | None = None

    def _append(target_line: str) -> None:
        if current_custom is not None:
            custom_raw.setdefault(current_custom, []).append(target_line)
        elif current == "combined":
            combined_lines.append(target_line)
        elif current is not None:
            sections[current].append(target_line)
        else:
            header_lines.append(target_line)

    for line in lines:
        if not line:
            _append("")
            continue
        found = _section_key(line)
        if found is not None:
            current, current_custom, remainder = found
            if current == "custom":
                assert current_custom is not None or found[1] is not None
                current_custom = found[1]
                custom_raw.setdefault(current_custom or "Section", [])
            else:
                current_custom = None
            if remainder:
                _append(remainder)
            continue
        _append(line)

    identity_lines = [*header_lines, *sections.get("basics", [])]

    full_text = "\n".join(lines)
    email_match = _EMAIL_RE.search(full_text)
    phone = ""
    for candidate in (m.group(0) for m in _PHONE_RE.finditer(full_text)):
        digits = re.sub(r"\D", "", candidate)
        if len(digits) < 9 and not candidate.startswith("+"):
            continue
        if _DATE_RANGE_RE.fullmatch(candidate.strip()):
            continue
        phone = _truncate(_clean(candidate), 64)
        break
    linkedin_match = _LINKEDIN_RE.search(full_text)
    bare_linkedin = None if linkedin_match else _LINKEDIN_BARE_RE.search(full_text)
    other_urls = [url for url in _URL_RE.findall(full_text) if "linkedin.com" not in url.lower()]
    if not other_urls:
        bare_site = _WEBSITE_BARE_RE.search(full_text)
        if bare_site and "linkedin.com" not in bare_site.group(0).lower():
            other_urls = [bare_site.group(0)]

    birth_date = _parse_birth_date(m.group(1)) if (m := _BIRTH_RE.search(full_text)) else None
    nationality = _detail(_NATIONALITY_RE.search(full_text))
    driving_license = _detail(_DRIVING_RE.search(full_text))
    marital_status = _detail(_MARITAL_RE.search(full_text))

    name_line = next(
        (line for line in identity_lines if not _is_meta_line(line) and _looks_like_name(line)),
        "",
    )
    words = name_line.split()
    first_name = words[0] if words else ""
    last_name = " ".join(words[1:]) if len(words) > 1 else ""
    # Adresse multi-lignes : réservée AVANT le choix du titre, pour qu'une
    # ligne de rue ne devienne jamais le headline et reste dans l'adresse.
    address = ""
    city = ""
    country = ""
    address_prefix_lines: list[str] = []
    _STREET_WORDS = {
        "rue", "avenue", "boulevard", "impasse", "chemin", "allee", "batiment",
        "quai", "residence", "appartement", "route", "square", "cours", "etage",
    }

    def _is_address_like(value: str) -> bool:
        folded = _fold(value)
        if folded[:1].isdigit():
            return True
        return bool(set(re.findall(r"[a-z]+", folded)) & _STREET_WORDS)

    def _address_prefix(trigger_index: int) -> list[str]:
        prefix: list[str] = []
        name_index: int | None = None
        if name_line.strip():
            name_index = next(
                (
                    i
                    for i, line in enumerate(identity_lines)
                    if line.strip() == name_line.strip()
                ),
                None,
            )
        for idx in range(trigger_index - 1, -1, -1):
            stripped = identity_lines[idx].strip()
            if (
                not stripped
                or stripped == name_line.strip()
                or "@" in stripped
                or "http" in stripped.lower()
                or _is_meta_line(stripped)
                or _contact_or_meta(stripped)
            ):
                break
            if (
                name_index is not None
                and idx == name_index + 1
                and not _is_address_like(stripped)
            ):
                # Ligne suivant le nom sans marqueur d'adresse : titre probable.
                break
            prefix.append(stripped)
        prefix.reverse()
        return prefix

    for index, line in enumerate(identity_lines):
        postal = _POSTAL_RE.search(line)
        if postal and "@" not in line and "http" not in line.lower():
            address_prefix_lines = _address_prefix(index)
            address = _truncate(
                _clean(", ".join([*address_prefix_lines, _clean(line)])), 255
            )
            city = _truncate(_clean(postal.group(2)), 128)
            tail = _clean(line[postal.end() :]).lstrip(", ")
            if tail:
                country = _truncate(tail, 128)
            break
        city_match = (
            _CITY_COUNTRY_RE.match(line.strip()) if len(line.strip()) <= 80 else None
        )
        if city_match:
            address_prefix_lines = _address_prefix(index)
            if address_prefix_lines:
                address = _truncate(_clean(", ".join(address_prefix_lines)), 255)
            city = _truncate(_clean(city_match.group(1)), 128)
            country = _truncate(_clean(city_match.group(2)), 128)
            break

    headline = ""
    for line in identity_lines:
        if (
            line == name_line
            or line in address_prefix_lines
            or "@" in line
            or "http" in line.lower()
        ):
            continue
        if _is_meta_line(line):
            continue
        if len(line) <= 120 and not _has_date(line) and re.search(r"[A-Za-zÀ-ÿ]{2,}", line):
            headline = line
            break

    # Secours identité : nom/titre tombés dans la section summary (« Profil »)
    if not name_line:
        for line in list(sections["summary"]):
            if line.strip() and not _is_meta_line(line) and _looks_like_name(line):
                name_line = line
                sections["summary"].remove(line)
                break
    if name_line:
        words = name_line.split()
        first_name = words[0] if words else ""
        last_name = " ".join(words[1:]) if len(words) > 1 else ""
    if not headline:
        for line in list(sections["summary"]):
            if (
                line.strip()
                and line != name_line
                and line not in address_prefix_lines
                and len(line) <= 120
                and not line.rstrip().endswith((".", ",", ";"))
                and len(line.split()) <= 8
                and not _has_date(line)
                and not _is_meta_line(line)
            ):
                headline = line
                sections["summary"].remove(line)
                break

    heuristic_used = False
    redistributed = False
    experience_entries = _parse_entries(sections["experiences"])
    education_entries = _parse_entries(sections["education"])

    if combined_lines:
        for entry in _parse_entries(combined_lines):
            if not (entry["title"] or entry["company"]):
                continue
            folded_title = _fold(entry["title"])
            if any(keyword in folded_title for keyword in _DEGREE_KEYWORDS):
                education_entries.append(entry)
            else:
                combined_certifications.append(entry)

    leftover = [
        line
        for line in identity_lines
        if line != name_line
        and line != headline
        and "@" not in line
        and "http" not in line.lower()
        and not _is_meta_line(line)
        and not _POSTAL_RE.search(line)
        and line not in address_prefix_lines
        and not (len(line.strip()) <= 80 and _CITY_COUNTRY_RE.match(line.strip()))
    ]
    pool = [line for line in (leftover + sections["summary"]) if line.strip()]

    needs_inference = (
        not experience_entries
        or not education_entries
        or not sections["skills"]
        or not sections["languages"]
    )
    inferred_summary_fallback: list[str] = []
    discarded_lines: list[str] = []
    if needs_inference:
        inferred_summary, inferred_exp, inferred_edu, inferred_skills, inferred_langs = (
            _infer_content(pool)
        )
        inferred_summary_fallback = inferred_summary
        # Entrées/lignes inférées dédoublonnées (slot déjà rempli par une section
        # titulée) : les réinjecter dans le résumé pour ne rien perdre silencieusement.
        if not experience_entries and inferred_exp:
            experience_entries = inferred_exp
            redistributed = True
        else:
            for entry in inferred_exp:
                discarded_lines.extend(_entry_lines(entry))
        if not education_entries and inferred_edu:
            education_entries = inferred_edu
            redistributed = True
        else:
            for entry in inferred_edu:
                discarded_lines.extend(_entry_lines(entry))
        if not sections["skills"] and inferred_skills:
            sections["skills"] = inferred_skills
            redistributed = True
        else:
            discarded_lines.extend(inferred_skills)
        if not sections["languages"] and inferred_langs:
            sections["languages"] = inferred_langs
            redistributed = True
        else:
            discarded_lines.extend(inferred_langs)
        if redistributed:
            sections["summary"] = [*inferred_summary, *discarded_lines]
            heuristic_used = True

    experiences = [
        Experience(
            title=_truncate(entry["title"], 255),
            company=_truncate(entry["company"], 255),
            location=_truncate(entry["location"], 255),
            start_date=entry["start_date"],
            end_date=entry["end_date"],
            current=entry["current"],
            description=_truncate(entry["description"], 5000),
            achievements=entry["achievements"][:20],
        )
        for entry in experience_entries
        if entry["title"] or entry["company"]
    ]

    def _joined_description(entry: dict) -> str:
        parts = [entry["description"]] if entry["description"] else []
        parts.extend(f"- {note}" for note in entry["achievements"] if note)
        return "\n".join(parts)

    education = [
        Education(
            degree=_truncate(entry["title"], 255),
            school=_truncate(entry["company"], 255),
            location=_truncate(entry["location"], 255),
            start_date=entry["start_date"],
            end_date=entry["end_date"],
            current=entry["current"],
            description=_truncate(_joined_description(entry), 5000),
        )
        for entry in education_entries
        if entry["title"] or entry["company"]
    ]
    skills = [
        _parse_skill(item)
        for line in sections["skills"]
        if line.strip()
        for item in re.split(r"[,;•·|]", line)
        if _clean(item)
    ][:50]
    languages = [
        _parse_language(item)
        for line in sections["languages"]
        if line.strip()
        for item in re.split(r"[,;•·|]", line)
        if _clean(item)
    ][:20]
    certifications = [
        _parse_certification(item) for item in sections["certifications"] if item.strip()
    ] + [
        Certification(
            name=_truncate(entry["title"], 255),
            issuer=_truncate(entry["company"], 255),
            date=entry["start_date"],
        )
        for entry in combined_certifications
    ]
    certifications = certifications[:20]
    interests = [
        Interest(name=_truncate(item, 128)) for item in _split_items(sections["interests"]) if item
    ][:20]
    qualities: list[str] = []
    for _item in _split_items(sections["qualities"]):
        _clean_item = _truncate(_item, 64)
        if _clean_item and _clean_item.lower() not in {q.lower() for q in qualities}:
            qualities.append(_clean_item)
    qualities = qualities[:20]

    summary = _clean(" ".join(sections["summary"]))
    if not summary and not redistributed:
        # Filet de sécurité : prose restante de l'en-tête (document sans titres
        # reconnus inclus), déjà filtrée des contacts/meta via `leftover` ;
        # préférer le résumé inféré (contacts également filtrés) quand il existe.
        # Les lignes inférées dédoublonnées (hors `inferred_summary`) y sont
        # réinjectées sinon elles disparaissent ; la voie `leftover` les contient
        # déjà sous forme brute, d'où l'append seulement sur la voie inférée.
        if inferred_summary_fallback:
            fallback_lines = [*inferred_summary_fallback, *discarded_lines]
        else:
            fallback_lines = list(leftover)
        if discarded_lines:
            heuristic_used = True
        summary = _clean(" ".join(fallback_lines))

    custom_sections: list[CustomSection] = []
    for custom_title, custom_lines in custom_raw.items():
        items: list[CustomSectionItem] = []
        for entry in _parse_entries(custom_lines):
            if not (entry["title"] or entry["company"] or entry["description"]):
                continue
            if entry["start_date"] and entry["end_date"]:
                date_text = f"{entry['start_date']} – {entry['end_date']}"
            elif entry["current"] and entry["start_date"]:
                date_text = f"{entry['start_date']} – Présent"
            elif entry["start_date"]:
                date_text = entry["start_date"]
            else:
                date_text = ""
            items.append(
                CustomSectionItem(
                    title=_truncate(entry["title"] or entry["company"], 255),
                    subtitle=_truncate(
                        entry["company"] if entry["title"] else entry["location"], 255
                    ),
                    date=_truncate(date_text, 64),
                    description=_truncate(_joined_description(entry), 5000),
                )
            )
        if items:
            custom_sections.append(
                CustomSection(title=_truncate(custom_title, 128), items=items[:20])
            )

    if not name_line:
        warnings.append("Nom non détecté : complétez l'identité manuellement.")
    if not email_match:
        warnings.append("E-mail non détecté : ajoutez-le manuellement.")
    if not experiences and not education:
        warnings.append("Aucune expérience ni formation détectée : vérifiez le contenu.")
    if heuristic_used:
        warnings.append(
            "Sections non détectées : structuration automatique approximative. Vérifiez le contenu."
        )
    if len(full_text.strip()) < 30:
        warnings.append("Le document semble vide ou non exploitable.")

    if len(experiences) > 20:
        experiences = experiences[:20]
        warnings.append(
            "Import volumineux : seules les 20 premières expériences ont été conservées."
        )
    if len(education) > 20:
        education = education[:20]
        warnings.append(
            "Import volumineux : seules les 20 premières formations ont été conservées."
        )
    if len(custom_sections) > 10:
        custom_sections = custom_sections[:10]
        warnings.append(
            "Import volumineux : seules les 10 premières sections personnalisées "
            "ont été conservées."
        )

    content = ResumeContent(
        basics=Basics(
            first_name=_truncate(first_name, 255),
            last_name=_truncate(last_name, 255),
            headline=_truncate(headline, 255),
            email=_truncate(email_match.group(0) if email_match else "", 255),
            phone=phone,
            address=address,
            city=city,
            country=country,
            linkedin_url=_truncate(
                linkedin_match.group(0)
                if linkedin_match
                else (f"https://www.{bare_linkedin.group(0)}" if bare_linkedin else ""),
                255,
            ),
            website=_truncate(other_urls[0] if other_urls else "", 255),
            birth_date=birth_date,
            nationality=nationality,
            driving_license=driving_license,
            marital_status=marital_status,
        ),
        summary=_truncate(summary, 5000),
        experiences=experiences,
        education=education,
        skills=skills,
        languages=languages,
        certifications=certifications,
        interests=interests,
        qualities=qualities,
        custom_sections=custom_sections,
    )
    return ImportResult(content=content, warnings=warnings)
