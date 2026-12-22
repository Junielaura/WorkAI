import re
import unicodedata
from datetime import date

from app.modules.cv.rich_text import rich_text_to_plain_text
from app.modules.cv.schemas import (
    AnalysisCheck,
    AnalysisOut,
    KeywordMatch,
    ResumeContent,
    SpellingIssue,
)

_WEAK_VERBS: dict[str, str] = {
    "responsable de": "responsable de",
    "responsable du": "responsable de",
    "en charge de": "en charge de",
    "charge de": "chargé de",
    "chargee de": "chargé de",
    "charge des": "chargé de",
    "chargee des": "chargé de",
    "participe": "participé",
    "participee": "participé",
    "participe a": "participé",
    "participee a": "participé",
    "aide": "aidé",
    "aidee": "aidé",
    "aide a": "aidé",
    "travaille": "travaillé",
    "travaillee": "travaillé",
    "assure": "assuré",
    "assuree": "assuré",
    "effectue": "effectué",
    "effectuee": "effectué",
    "implique": "impliqué",
    "impliquee": "impliqué",
    "collabore": "collaboré",
    "collaboree": "collaboré",
    "contribue": "contribué",
    "contribuee": "contribué",
    "managed": "managed",
    "manage": "managed",
    "responsible for": "responsible for",
    "was responsible for": "responsible for",
    "helped": "helped",
    "assisted": "assisted",
    "worked on": "worked on",
    "worked": "worked on",
    "participated in": "participated in",
    "in charge of": "in charge of",
    "handled": "handled",
    "duties included": "duties included",
}

_ACTION_VERBS: dict[str, str] = {
    "developpe": "développé",
    "developpee": "développé",
    "concu": "conçu",
    "concue": "conçu",
    "cree": "créé",
    "creee": "créé",
    "mis en place": "mis en place",
    "mise en place": "mis en place",
    "dirige": "dirigé",
    "dirigee": "dirigé",
    "pilote": "piloté",
    "pilotee": "piloté",
    "optimise": "optimisé",
    "optimisee": "optimisé",
    "automatise": "automatisé",
    "automatisee": "automatisé",
    "deploye": "déployé",
    "deployee": "déployé",
    "coordonne": "coordonné",
    "coordonnee": "coordonné",
    "analyse": "analysé",
    "analysee": "analysé",
    "ameliore": "amélioré",
    "amelioree": "amélioré",
    "reduit": "réduit",
    "reduite": "réduit",
    "augmente": "augmenté",
    "augmentee": "augmenté",
    "gere": "géré",
    "geree": "géré",
    "supervise": "supervisé",
    "supervisee": "supervisé",
    "forme": "formé",
    "formee": "formé",
    "lance": "lancé",
    "lancee": "lancé",
    "negocie": "négocié",
    "negociee": "négocié",
    "structure": "structuré",
    "structuree": "structuré",
    "industrialise": "industrialisé",
    "industrialisee": "industrialisé",
    "maintenu": "maintenu",
    "realise": "réalisé",
    "realisee": "réalisé",
    "developed": "developed",
    "designed": "designed",
    "created": "created",
    "implemented": "implemented",
    "led": "led",
    "built": "built",
    "launched": "launched",
    "optimized": "optimized",
    "automated": "automated",
    "deployed": "deployed",
    "coordinated": "coordinated",
    "analyzed": "analyzed",
    "improved": "improved",
    "reduced": "reduced",
    "increased": "increased",
    "supervised": "supervised",
    "trained": "trained",
    "negotiated": "negotiated",
    "maintained": "maintained",
    "delivered": "delivered",
    "architected": "architected",
    "streamlined": "streamlined",
    "spearheaded": "spearheaded",
}

_TYPO_MAP: dict[str, str] = {
    "developpeur": "développeur",
    "developpeuse": "développeuse",
    "developpement": "développement",
    "developper": "développer",
    "recu": "reçu",
    "recus": "reçus",
    "experiance": "expérience",
    "teh": "the",
    "managment": "management",
    "responsability": "responsibility",
    "buisness": "business",
    "recieve": "receive",
    "seperate": "separate",
    "definately": "definitely",
    "occured": "occurred",
    "acheived": "achieved",
    "competance": "compétence",
    "conaissance": "connaissance",
    "profesionnel": "professionnel",
    "entrprise": "entreprise",
}

_STOPWORDS: set[str] = {
    # French
    "les", "des", "une", "aux", "pour", "par", "sur", "dans", "avec", "sans",
    "sous", "entre", "vers", "chez", "que", "qui", "quoi", "dont", "ou", "et",
    "est", "sont", "etre", "avoir", "fait", "faire", "plus", "tres", "bien",
    "son", "sa", "ses", "leur", "leurs", "notre", "nos", "votre", "vos", "mes",
    "mon", "ton", "tes", "il", "elle", "ils", "elles", "nous", "vous", "je",
    "tu", "on", "au", "du", "en", "de", "la", "le", "un", "ce", "cet", "cette",
    "ces", "cela", "celui", "celle", "comme", "mais", "donc", "car", "ne",
    "pas", "non", "oui", "tout", "tous", "toute", "toutes", "autre", "autres",
    "meme", "aussi", "encore", "deja", "afin", "lors", "selon", "depuis",
    "pendant", "apres", "avant", "dune", "dun", "qu", "l", "d", "a",
    "recherchons", "recherche", "profil", "poste", "offre", "mission",
    "missions", "rejoindre", "equipe", "candidat", "candidate",
    # English
    "the", "and", "for", "with", "from", "that", "this", "these", "those",
    "you", "your", "our", "their", "are", "was", "were", "been", "being",
    "have", "has", "had", "will", "would", "can", "could", "should", "may",
    "might", "must", "not", "but", "or", "nor", "into", "onto", "about",
    "above", "after", "before", "between", "through", "during", "under",
    "over", "such", "than", "then", "them", "they", "his", "her", "its",
    "who", "whom", "which", "what", "when", "where", "why", "how", "all",
    "any", "both", "each", "few", "more", "most", "other", "some", "only",
    "own", "same", "too", "very", "also", "looking", "seeking", "join",
    "role", "position", "job", "team",
}

_CHECK_WEIGHTS = {
    "identity": 10,
    "contact": 10,
    "headline": 5,
    "summary": 10,
    "experience": 15,
    "skills": 10,
    "quantification": 10,
    "verbs": 10,
    "dates": 5,
    "length": 5,
    "spelling": 5,
    "structure": 5,
}

_QUANTIFIED_RE = re.compile(
    r"[\d%€$£]|\b(?:millions?|milliards?|milliers?|thousands?|pourcent|percent|k€|m€)\b",
    re.IGNORECASE,
)
_WORD_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9][A-Za-zÀ-ÖØ-öø-ÿ0-9'-]*")


def _strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(char for char in decomposed if not unicodedata.combining(char))


def _normalize(value: str) -> str:
    normalized = _strip_accents(value).lower()
    return re.sub(r"[^a-z0-9]+", " ", normalized).strip()


def _phrase_present(normalized_text: str, phrase: str) -> bool:
    return re.search(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])", normalized_text) is not None


def _plain(value: str) -> str:
    lines = []
    for line in rich_text_to_plain_text(value).splitlines():
        lines.append(re.sub(r"^(?:-|\d+\.)\s+", "", line))
    return "\n".join(lines)


def _resume_strings(content: ResumeContent) -> list[str]:
    basics = content.basics
    values = [
        basics.first_name,
        basics.last_name,
        basics.headline,
        basics.email,
        basics.phone,
        basics.address,
        basics.city,
        basics.departement,
        basics.region,
        basics.country,
        basics.linkedin_url,
        basics.website,
        basics.nationality,
        basics.driving_license,
        basics.marital_status,
        basics.birth_place,
        content.summary,
    ]
    for experience in content.experiences:
        values.extend(
            [
                experience.title,
                experience.company,
                experience.location,
                experience.description,
                *experience.achievements,
            ]
        )
    for education in content.education:
        values.extend(
            [education.degree, education.school, education.location, education.description]
        )
    for skill in content.skills:
        values.extend([skill.name, skill.category])
    for language in content.languages:
        values.extend([language.name, language.level])
    for certification in content.certifications:
        values.extend([certification.name, certification.issuer, certification.url])
    for interest in content.interests:
        values.append(interest.name)
    values.extend(content.qualities)
    for section in content.custom_sections:
        values.append(section.title)
        for item in section.items:
            values.extend([item.title, item.subtitle, item.date, item.description])
    strings: list[str] = []
    for value in values:
        plain = _plain(value).strip() if value else ""
        if plain:
            strings.append(plain)
    return strings


def _experience_text(content: ResumeContent) -> str:
    parts: list[str] = []
    for experience in content.experiences:
        parts.extend(
            [
                experience.title,
                experience.company,
                _plain(experience.description),
            ]
        )
        parts.extend(_plain(achievement) for achievement in experience.achievements)
    return _normalize(" ".join(parts))


def _matched_phrases(normalized_text: str, mapping: dict[str, str]) -> list[str]:
    matched: list[str] = []
    seen: set[str] = set()
    for phrase in sorted(mapping, key=len, reverse=True):
        if _phrase_present(normalized_text, phrase):
            label = mapping[phrase]
            if label not in seen:
                seen.add(label)
                matched.append(label)
    return matched


def _quantification(content: ResumeContent) -> tuple[int, float]:
    lines: list[str] = []
    for experience in content.experiences:
        description = _plain(experience.description)
        if description.strip():
            lines.extend(
                line.strip()
                for line in description.splitlines()
                if line.strip()
            )
        for achievement in experience.achievements:
            lines.extend(
                line.strip()
                for line in _plain(achievement).splitlines()
                if line.strip()
            )
    if not lines:
        return 0, 0.0
    quantified = sum(1 for line in lines if _QUANTIFIED_RE.search(line))
    return quantified, round(quantified / len(lines), 2)


def _date_key(value: str, *, is_end: bool) -> tuple[int, int]:
    parts = value.split("-")
    year = int(parts[0])
    month = int(parts[1]) if len(parts) > 1 else (12 if is_end else 1)
    return year, month


def _date_issues(content: ResumeContent) -> list[str]:
    issues: list[str] = []
    today = date.today()
    now_key = (today.year, today.month)

    def check_entry(
        start_date: str | None,
        end_date: str | None,
        current: bool,
        intervals: list[tuple[tuple[int, int], tuple[int, int]]],
        *,
        flag_missing: bool,
    ) -> None:
        start = start_date or None
        end = end_date or None
        if flag_missing and not start and not end and not current:
            issues.append("missing_start_date")
        if not start and end:
            issues.append("end_without_start")
        if current and end:
            issues.append("current_with_end_date")
        if start and end:
            start_key = _date_key(start, is_end=False)
            end_key = _date_key(end, is_end=True)
            if start_key > end_key:
                issues.append("start_after_end")
            intervals.append((start_key, end_key))
        elif start:
            intervals.append(
                (_date_key(start, is_end=False), (9999, 12))
            )
        if start and _date_key(start, is_end=False) > now_key:
            issues.append("future_start")

    experience_intervals: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for experience in content.experiences:
        check_entry(
            experience.start_date,
            experience.end_date,
            experience.current,
            experience_intervals,
            flag_missing=True,
        )

    education_intervals: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for education in content.education:
        check_entry(
            education.start_date,
            education.end_date,
            education.current,
            education_intervals,
            flag_missing=False,
        )

    for intervals in (experience_intervals, education_intervals):
        intervals.sort(key=lambda interval: interval[0])
        if any(
            previous[1] >= current[0]
            for previous, current in zip(intervals, intervals[1:], strict=False)
        ):
            issues.append("overlapping_experience")
            break

    deduped: list[str] = []
    for issue in issues:
        if issue not in deduped:
            deduped.append(issue)
    return deduped


def _context_snippet(text: str, start: int, end: int, radius: int = 25) -> str:
    left = max(0, start - radius)
    right = min(len(text), end + radius)
    snippet = " ".join(text[left:right].split())
    return f"…{snippet}…" if snippet else text[max(0, start):end]


def _spelling_issues(content: ResumeContent) -> list[SpellingIssue]:
    blocks: list[str] = [content.basics.headline, content.summary]
    for experience in content.experiences:
        blocks.extend(
            [
                experience.title,
                experience.company,
                experience.description,
                *experience.achievements,
            ]
        )
    for education in content.education:
        blocks.extend([education.degree, education.school, education.description])
    blocks.extend(content.qualities)
    for section in content.custom_sections:
        blocks.append(section.title)
        for item in section.items:
            blocks.extend([item.title, item.subtitle, item.description])

    issues: list[SpellingIssue] = []

    for raw_block in blocks:
        block = _plain(raw_block)
        if not block:
            continue

        for match in re.finditer(r"[A-Za-zÀ-ÖØ-öø-ÿ']+", block):
            normalized = _normalize(match.group(0))
            suggestion = _TYPO_MAP.get(normalized)
            if suggestion is not None and suggestion.lower() != match.group(0).lower():
                issues.append(
                    SpellingIssue(
                        word=match.group(0),
                        suggestion=suggestion,
                        context=_context_snippet(block, match.start(), match.end()),
                    )
                )

        for match in re.finditer(
            r"\b([A-Za-zÀ-ÖØ-öø-ÿ']{2,})\s+\1\b", block, flags=re.IGNORECASE
        ):
            issues.append(
                SpellingIssue(
                    word=match.group(1),
                    suggestion=match.group(1),
                    context=_context_snippet(block, match.start(), match.end()),
                )
            )

        for match in re.finditer(r"[^\S\n]{2,}", block):
            issues.append(
                SpellingIssue(
                    word="double space",
                    suggestion="single space",
                    context=_context_snippet(block, match.start(), match.end()),
                )
            )

        for match in re.finditer(r"[ \t]+$", block, flags=re.MULTILINE):
            issues.append(
                SpellingIssue(
                    word="trailing space",
                    suggestion="remove trailing space",
                    context=_context_snippet(block, match.start(), match.end()),
                )
            )

        for match in re.finditer(
            r"(?:^|[.!?]\s+|\n)([a-zà-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ']*)", block
        ):
            token = match.group(1)
            start = match.start(1)
            issues.append(
                SpellingIssue(
                    word=token,
                    suggestion=token[0].upper() + token[1:],
                    context=_context_snippet(block, start, start + len(token)),
                )
            )

    deduped: list[SpellingIssue] = []
    seen: set[tuple[str, str, str]] = set()
    for issue in issues:
        key = (issue.word, issue.suggestion, issue.context)
        if key not in seen:
            seen.add(key)
            deduped.append(issue)
    return deduped[:30]


def _tokenize_keywords(text: str) -> list[str]:
    normalized = _normalize(text)
    tokens = [
        token
        for token in normalized.split()
        if len(token) >= 3 and token not in _STOPWORDS and not token.isdigit()
    ]
    return tokens


def _extract_keywords(job_description: str) -> list[str]:
    tokens = _tokenize_keywords(job_description)
    keywords: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        if token not in seen:
            seen.add(token)
            keywords.append(token)
    for first, second in zip(tokens, tokens[1:], strict=False):
        bigram = f"{first} {second}"
        if bigram not in seen:
            seen.add(bigram)
            keywords.append(bigram)
    return keywords


def _resume_corpus(content: ResumeContent) -> tuple[set[str], set[str], str]:
    strings = _resume_strings(content)
    tokens: list[str] = []
    for value in strings:
        tokens.extend(_normalize(value).split())
    unigrams = set(tokens)
    bigrams = {
        f"{first} {second}"
        for first, second in zip(tokens, tokens[1:], strict=False)
    }
    return unigrams, bigrams, _normalize(" ".join(strings))


def _keyword_match(
    content: ResumeContent, job_description: str
) -> tuple[KeywordMatch | None, int | None]:
    if not job_description.strip():
        return None, None
    keywords = _extract_keywords(job_description)
    if not keywords:
        match = KeywordMatch(matched=[], missing=[], coverage=0.0)
        return match, 0

    unigrams, bigrams, normalized_corpus = _resume_corpus(content)
    matched: list[str] = []
    missing: list[str] = []
    for keyword in keywords:
        parts = keyword.split()
        if len(parts) == 1:
            is_match = keyword in unigrams
        else:
            is_match = (
                keyword in bigrams
                or keyword in normalized_corpus
                or all(part in unigrams for part in parts)
            )
        (matched if is_match else missing).append(keyword)

    coverage = round(len(matched) / len(keywords), 3)
    score = round(coverage * 100)
    return KeywordMatch(matched=matched, missing=missing, coverage=coverage), score


def _check(
    check_id: str,
    label: str,
    status: str,
    detail: str,
    suggestion: str,
) -> AnalysisCheck:
    return AnalysisCheck(
        id=check_id,
        label=label,
        status=status,  # type: ignore[arg-type]
        weight=_CHECK_WEIGHTS[check_id],
        detail=detail,
        suggestion=suggestion,
    )


def _missing_fields(content: ResumeContent) -> list[str]:
    basics = content.basics
    missing: list[str] = []
    if not basics.first_name.strip():
        missing.append("first_name")
    if not basics.last_name.strip():
        missing.append("last_name")
    if not basics.email.strip():
        missing.append("email")
    if not basics.phone.strip():
        missing.append("phone")
    if not basics.headline.strip():
        missing.append("headline")
    if not _plain(content.summary).strip():
        missing.append("summary")
    if not any(
        (
            experience.title
            or experience.company
            or _plain(experience.description)
        ).strip()
        for experience in content.experiences
    ):
        missing.append("experiences")
    if not any(skill.name.strip() for skill in content.skills):
        missing.append("skills")
    return missing


def analyze_content(
    content: ResumeContent,
    *,
    job_description: str = "",
    language: str = "fr",
) -> AnalysisOut:
    is_en = language == "en"

    def t(fr: str, en: str) -> str:
        return en if is_en else fr

    strings = _resume_strings(content)
    word_count = sum(len(value.split()) for value in strings)
    page_estimate = round(max(1.0, word_count / 450), 1)
    missing_fields = _missing_fields(content)

    exp_text = _experience_text(content)
    action_verbs = _matched_phrases(exp_text, _ACTION_VERBS)
    weak_verbs = _matched_phrases(exp_text, _WEAK_VERBS)
    quantified_count, quantified_ratio = _quantification(content)
    date_issues = _date_issues(content)
    spelling_issues = _spelling_issues(content)
    keyword_match, job_match_score = _keyword_match(content, job_description)

    basics = content.basics
    checks: list[AnalysisCheck] = []

    identity_present = bool(basics.first_name.strip()) and bool(basics.last_name.strip())
    identity_partial = bool(basics.first_name.strip() or basics.last_name.strip())
    checks.append(
        _check(
            "identity",
            t("Identité", "Identity"),
            "pass" if identity_present else ("warn" if identity_partial else "fail"),
            t("Prénom et nom renseignés.", "First and last name provided.")
            if identity_present
            else t("Prénom ou nom manquant.", "First or last name missing."),
            t("Ajoutez votre prénom et votre nom.", "Add your first and last name."),
        )
    )

    contact_present = bool(basics.email.strip()) and bool(basics.phone.strip())
    contact_partial = bool(basics.email.strip() or basics.phone.strip())
    checks.append(
        _check(
            "contact",
            t("Contact", "Contact"),
            "pass" if contact_present else ("warn" if contact_partial else "fail"),
            t("Email et téléphone renseignés.", "Email and phone provided.")
            if contact_present
            else t("Email ou téléphone manquant.", "Email or phone missing."),
            t("Ajoutez un email et un téléphone.", "Add an email and a phone number."),
        )
    )

    checks.append(
        _check(
            "headline",
            t("Titre du profil", "Headline"),
            "pass" if basics.headline.strip() else "fail",
            t("Titre professionnel renseigné.", "Professional headline provided.")
            if basics.headline.strip()
            else t("Titre professionnel manquant.", "Professional headline missing."),
            t("Ajoutez un titre professionnel clair.", "Add a clear professional headline."),
        )
    )

    summary_len = len(_plain(content.summary).strip())
    if summary_len >= 30:
        summary_status, summary_detail = "pass", t(
            "Résumé suffisamment développé.", "Summary is detailed enough."
        )
    elif summary_len > 0:
        summary_status, summary_detail = "warn", t(
            "Résumé trop court.", "Summary is too short."
        )
    else:
        summary_status, summary_detail = "fail", t(
            "Résumé manquant.", "Summary missing."
        )
    checks.append(
        _check(
            "summary",
            t("Résumé", "Summary"),
            summary_status,
            summary_detail,
            t(
                "Rédigez un résumé de 2 à 3 phrases orienté résultats.",
                "Write a 2-3 sentence results-oriented summary.",
            ),
        )
    )

    valid_experiences = [
        experience
        for experience in content.experiences
        if (
            experience.title
            or experience.company
            or _plain(experience.description)
        ).strip()
    ]
    if valid_experiences and any(
        experience.title.strip() and experience.company.strip()
        for experience in valid_experiences
    ):
        exp_status, exp_detail = "pass", t(
            "Expériences professionnelles renseignées.",
            "Professional experiences provided.",
        )
    elif valid_experiences:
        exp_status, exp_detail = "warn", t(
            "Expériences incomplètes (titre ou entreprise manquant).",
            "Incomplete experiences (missing title or company).",
        )
    else:
        exp_status, exp_detail = "fail", t(
            "Aucune expérience professionnelle.", "No professional experience."
        )
    checks.append(
        _check(
            "experience",
            t("Expériences", "Experience"),
            exp_status,
            exp_detail,
            t(
                "Ajoutez vos expériences avec titre et entreprise.",
                "Add experiences with title and company.",
            ),
        )
    )

    skills_present = any(skill.name.strip() for skill in content.skills)
    checks.append(
        _check(
            "skills",
            t("Compétences", "Skills"),
            "pass" if skills_present else "fail",
            t("Compétences renseignées.", "Skills provided.")
            if skills_present
            else t("Aucune compétence renseignée.", "No skills provided."),
            t(
                "Ajoutez une section compétences ciblée sur l'offre.",
                "Add a skills section tailored to the job offer.",
            ),
        )
    )

    if quantified_ratio >= 0.5:
        quant_status, quant_detail = "pass", t(
            "Résultats suffisamment quantifiés.", "Results are sufficiently quantified."
        )
    elif quantified_ratio > 0:
        quant_status, quant_detail = "warn", t(
            "Peu de résultats quantifiés.", "Few quantified results."
        )
    else:
        quant_status, quant_detail = "fail", t(
            "Aucun résultat quantifié.", "No quantified results."
        )
    checks.append(
        _check(
            "quantification",
            t("Résultats quantifiés", "Quantified results"),
            quant_status,
            quant_detail,
            t(
                "Ajoutez des chiffres, pourcentages ou montants à vos réalisations.",
                "Add numbers, percentages or amounts to your achievements.",
            ),
        )
    )

    if action_verbs and not weak_verbs:
        verbs_status, verbs_detail = "pass", t(
            "Verbes d'action forts utilisés.", "Strong action verbs used."
        )
    elif action_verbs or weak_verbs:
        verbs_status, verbs_detail = "warn", t(
            "Mélange de verbes forts et de verbes faibles.",
            "Mix of strong and weak verbs.",
        )
    else:
        verbs_status, verbs_detail = "fail", t(
            "Aucun verbe d'action détecté.", "No action verbs detected."
        )
    checks.append(
        _check(
            "verbs",
            t("Verbes d'action", "Action verbs"),
            verbs_status,
            verbs_detail,
            t(
                "Remplacez les verbes faibles par des verbes d'action forts.",
                "Replace weak verbs with strong action verbs.",
            ),
        )
    )

    if date_issues:
        dates_status, dates_detail = "fail", t(
            "Anomalies de dates détectées.", "Date issues detected."
        )
    elif any(experience.start_date for experience in content.experiences):
        dates_status, dates_detail = "pass", t(
            "Dates cohérentes.", "Dates are consistent."
        )
    elif content.experiences:
        dates_status, dates_detail = "warn", t(
            "Dates d'expérience manquantes.", "Experience dates missing."
        )
    else:
        dates_status, dates_detail = "fail", t(
            "Aucune date d'expérience.", "No experience dates."
        )
    checks.append(
        _check(
            "dates",
            t("Dates", "Dates"),
            dates_status,
            dates_detail,
            t(
                "Corrigez les dates manquantes, futures ou incohérentes.",
                "Fix missing, future or inconsistent dates.",
            ),
        )
    )

    if word_count == 0:
        length_status, length_detail = "fail", t(
            "CV vide.", "Resume is empty."
        )
    elif 250 <= word_count <= 900 and page_estimate <= 2:
        length_status, length_detail = "pass", t(
            "Longueur adaptée.", "Length is appropriate."
        )
    else:
        length_status, length_detail = "warn", t(
            "Longueur hors de la cible (250 à 900 mots, 2 pages max).",
            "Length outside target (250-900 words, max 2 pages).",
        )
    checks.append(
        _check(
            "length",
            t("Longueur", "Length"),
            length_status,
            length_detail,
            t(
                "Visez 250 à 900 mots et deux pages maximum.",
                "Aim for 250-900 words and at most two pages.",
            ),
        )
    )

    if not spelling_issues:
        spelling_status, spelling_detail = "pass", t(
            "Aucune faute détectée.", "No typos detected."
        )
    elif len(spelling_issues) <= 2:
        spelling_status, spelling_detail = "warn", t(
            "Quelques fautes ou problèmes de typographie.",
            "A few typos or typography issues.",
        )
    else:
        spelling_status, spelling_detail = "fail", t(
            "Nombreuses fautes ou problèmes de typographie.",
            "Many typos or typography issues.",
        )
    checks.append(
        _check(
            "spelling",
            t("Orthographe", "Spelling"),
            spelling_status,
            spelling_detail,
            t(
                "Corrigez les fautes et espaces signalés.",
                "Fix the flagged typos and spacing issues.",
            ),
        )
    )

    populated_sections = sum(
        [
            bool(_plain(content.summary).strip()),
            bool(valid_experiences),
            any(
                education.degree.strip() or education.school.strip()
                for education in content.education
            ),
            skills_present,
            any(language.name.strip() for language in content.languages),
            any(certification.name.strip() for certification in content.certifications),
        ]
    )
    if populated_sections >= 3:
        structure_status, structure_detail = "pass", t(
            "Structure complète et compatible ATS.",
            "Complete and ATS-friendly structure.",
        )
    elif populated_sections == 2:
        structure_status, structure_detail = "warn", t(
            "Structure un peu sparse.", "Structure is a bit sparse."
        )
    else:
        structure_status, structure_detail = "fail", t(
            "Structure trop incomplète.", "Structure is too incomplete."
        )
    checks.append(
        _check(
            "structure",
            t("Structure / ATS", "Structure / ATS"),
            structure_status,
            structure_detail,
            t(
                "Ajoutez les sections clés (résumé, expériences, compétences, formation).",
                "Add key sections (summary, experience, skills, education).",
            ),
        )
    )

    status_factor = {"pass": 1.0, "warn": 0.5, "fail": 0.0}
    weighted = sum(check.weight * status_factor[check.status] for check in checks)
    ats_score = max(0, min(100, round(weighted)))

    fixes: list[str] = []
    ordered_checks = sorted(
        checks,
        key=lambda check: (
            0 if check.status == "fail" else 1,
            -check.weight,
        ),
    )
    for check in ordered_checks:
        if check.status in ("fail", "warn") and check.suggestion not in fixes:
            fixes.append(check.suggestion)
        if len(fixes) >= 5:
            break
    if keyword_match and keyword_match.missing and len(fixes) < 5:
        missing_sample = ", ".join(keyword_match.missing[:5])
        fixes.append(
            t(
                f"Ajoutez les mots-clés manquants de l'offre : {missing_sample}.",
                f"Add missing job keywords: {missing_sample}.",
            )
        )

    return AnalysisOut(
        ats_score=ats_score,
        job_match_score=job_match_score,
        checks=checks,
        keywords=keyword_match,
        action_verbs=action_verbs,
        weak_verbs=weak_verbs,
        quantified_count=quantified_count,
        quantified_ratio=quantified_ratio,
        date_issues=date_issues,
        missing_fields=missing_fields,
        word_count=word_count,
        page_estimate=page_estimate,
        spelling_issues=spelling_issues,
        top_fixes=fixes[:5],
    )
