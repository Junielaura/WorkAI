# Vignettes réalistes des modèles et découpage des CV importés — Plan d'implémentation

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Afficher dans la galerie de modèles de vrais mini-CV (contenu d'exemple réaliste, esprit cv.fr) et séparer les sections des CV importés au lieu d'un bloc unique.

**Architecture:** Le frontend réutilise `ResumePreview` (source de vérité unique) avec un contenu d'exemple partagé pour les vignettes. Le backend renforce le parseur déterministe (`cv_import.py`) : normalisation des titres, nouveaux alias, pseudo-section `basics`, puis un fallback heuristique qui classe les lignes (dates, diplômes, langues, compétences) quand aucun titre n'est détecté.

**Tech Stack:** Next.js 14 / React 18 / TypeScript / Tailwind, Vitest ; FastAPI / Python 3.11 / pytest / ruff.

## Global Constraints

- Aucune nouvelle dépendance (ni front, ni back).
- Import **déterministe** : pas de LLM, pas d'OCR, pas de conservation de la mise en page source.
- Ne pas copier d'assets cv.fr ; s'inspirer uniquement des codes de présentation.
- Libellés UI en français.
- Tous les tests existants doivent rester verts :
  `cd backend && pytest tests/test_cv_import.py -q`.
- Dépôt racine = `/home/laura` (beaucoup de fichiers non liés). **Ne jamais commiter** d'autres fichiers que ceux du périmètre ; demander confirmation avant tout `git commit`.
- Vérifications finales :
  `cd backend && ruff check app/services/cv_import.py tests/test_cv_import.py && pytest tests/test_cv_import.py -q`,
  `cd frontend && npm run typecheck && npm run lint && npm run test`.

---

### Task 1: Reconnaissance des titres (normalisation + alias + `basics`)

**Files:**
- Modify: `backend/app/services/cv_import.py` (fonctions `_fold`, `_SECTION_ALIASES`, `_CUSTOM_ALIASES`, `_SECTION_KEYS`, `_section_key`, adresse/nom/titre)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Produces (utilisé par Task 2) :
  - `_normalize_heading(value: str) -> str`
  - `_is_meta_line(line: str) -> bool` (module-level)
  - `identity_lines: list[str]` dans `parse_resume`
  - `_SECTION_ALIASES` normalisé ; section pseudo `"basics"` acceptée par `_section_key`

- [ ] **Step 1: Write the failing tests**

Ajouter à la fin de `backend/tests/test_cv_import.py` :

```python
def test_parse_recognizes_combined_and_spaced_headings() -> None:
    text = """Jean Dupont
Data Analyst
jean.dupont@example.com
FORMATION ET CERTIFICATIONS
Master MIAGE — Université Paris
2018 - 2020
C O M P É T E N C E S
Python, SQL
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert len(content.education) == 1
    assert content.education[0].degree == "Master MIAGE"
    assert [skill.name for skill in content.skills] == ["Python", "SQL"]


def test_parse_contact_heading_feeds_identity_not_profile() -> None:
    text = """Coordonnées
Jean Dupont
jean.dupont@example.com
+33 6 12 34 56 78
12 rue de Rivoli, 75001 Paris, France
Profil
Data analyst orienté produit.
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert content.basics.first_name == "Jean"
    assert content.basics.last_name == "Dupont"
    assert content.basics.email == "jean.dupont@example.com"
    assert content.basics.city == "Paris"
    assert content.basics.country == "France"
    assert content.summary.startswith("Data analyst")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && pytest tests/test_cv_import.py::test_parse_recognizes_combined_and_spaced_headings tests/test_cv_import.py::test_parse_contact_heading_feeds_identity_not_profile -v`
Expected: FAIL (education vide / heading non reconnu, `basics` non reconnu).

- [ ] **Step 3: Ajouter `_normalize_heading` après `_fold`**

Dans `backend/app/services/cv_import.py`, juste après la fonction `_fold` (qui se termine par `return ... .lower().strip()`), insérer :

```python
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
```

- [ ] **Step 4: Renommer et normaliser les dictionnaires d'alias**

Remplacer `_SECTION_ALIASES: dict[str, str] = {` par `_RAW_SECTION_ALIASES: dict[str, str] = {`, puis **avant** la dernière accolade fermante du dictionnaire (juste après `"passe-temps": "interests",`), ajouter :

```python
    "formation et certifications": "education",
    "formations et certifications": "education",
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
```

Puis, après la fermeture de ce dictionnaire, ajouter :

```python
_SECTION_ALIASES: dict[str, str] = {
    _normalize_heading(key): value for key, value in _RAW_SECTION_ALIASES.items()
}
```

Renommer `_CUSTOM_ALIASES: dict[str, str] = {` en `_RAW_CUSTOM_ALIASES: dict[str, str] = {`, puis après sa fermeture, ajouter :

```python
_CUSTOM_ALIASES: dict[str, str] = {
    _normalize_heading(key): value for key, value in _RAW_CUSTOM_ALIASES.items()
}
```

- [ ] **Step 5: Ajouter la pseudo-section `basics`**

Dans `_SECTION_KEYS`, ajouter `"basics",` :

```python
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
```

- [ ] **Step 6: Utiliser `_normalize_heading` dans `_section_key`**

Remplacer entièrement `_section_key` par :

```python
def _section_key(line: str) -> tuple[str, str | None, str] | None:
    cleaned = re.sub(r"^[\s•\-–*\d.)]+", "", line).strip()
    remainder = ""
    if ":" in cleaned:
        head, _, tail = cleaned.partition(":")
        if _normalize_heading(head) in _SECTION_ALIASES or _normalize_heading(
            head
        ) in _CUSTOM_ALIASES:
            cleaned, remainder = head, tail.strip()
    normalized = _normalize_heading(cleaned)
    if normalized in _SECTION_ALIASES:
        return _SECTION_ALIASES[normalized], None, remainder
    if normalized in _CUSTOM_ALIASES:
        return "custom", _CUSTOM_ALIASES[normalized], remainder
    return None
```

- [ ] **Step 7: Remonter `_is_meta_line` au niveau module**

Après la fonction `_detail` (qui se termine par `return _clean(match.group(1)).strip(" .,;:-")`), insérer :

```python
def _is_meta_line(line: str) -> bool:
    return bool(
        _BIRTH_RE.search(line)
        or _NATIONALITY_RE.search(line)
        or _DRIVING_RE.search(line)
        or _MARITAL_RE.search(line)
        or _POSTAL_RE.search(line)
        or _CITY_COUNTRY_RE.match(line.strip())
    )
```

Puis, dans `parse_resume`, **supprimer** la définition locale :

```python
    def _is_meta_line(line: str) -> bool:
        return bool(
            _BIRTH_RE.search(line)
            or _NATIONALITY_RE.search(line)
            or _DRIVING_RE.search(line)
            or _MARITAL_RE.search(line)
            or _POSTAL_RE.search(line)
            or _CITY_COUNTRY_RE.match(line.strip())
        )
```

- [ ] **Step 8: Introduire `identity_lines` et l'utiliser**

Juste après la boucle de parsing (après le bloc `for line in lines: ... _append(line)` et avant `full_text = "\n".join(lines)`), ajouter :

```python
    identity_lines = [*header_lines, *sections.get("basics", [])]
```

Remplacer `for line in header_lines:` (boucle de détection d'adresse) par `for line in identity_lines:`.

Remplacer :

```python
    name_line = next(
        (line for line in header_lines if not _is_meta_line(line) and _looks_like_name(line)),
        "",
    )
```

par :

```python
    name_line = next(
        (line for line in identity_lines if not _is_meta_line(line) and _looks_like_name(line)),
        "",
    )
```

Remplacer la boucle de détection du titre :

```python
    for line in header_lines:
        if line == name_line or "@" in line or "http" in line.lower():
```

par :

```python
    for line in identity_lines:
        if line == name_line or "@" in line or "http" in line.lower():
```

- [ ] **Step 9: Run tests to verify they pass**

Run: `cd backend && pytest tests/test_cv_import.py -q`
Expected: PASS (les 2 nouveaux tests + les tests existants).

- [ ] **Step 10: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add backend/app/services/cv_import.py backend/tests/test_cv_import.py
git commit -m "feat(cv): robust section heading detection for imported resumes"
```

---

### Task 2: Fallback heuristique qui sépare les sections (fin du bloc unique)

**Files:**
- Modify: `backend/app/services/cv_import.py` (`parse_resume`, nouveaux helpers)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes: `_normalize_heading`, `_is_meta_line`, `identity_lines`, `basics` (Task 1)
- Produces:
  - `_contact_or_meta(line: str) -> bool`
  - `_is_language_line(line: str, folded: str) -> bool`
  - `_is_skill_line(line: str, folded: str) -> bool`
  - `_infer_content(lines: list[str]) -> tuple[list[str], list[dict], list[dict], list[str], list[str]]`
    (summary_lines, experience_entries, education_entries, skill_lines, language_lines)

- [ ] **Step 1: Write the failing test**

Ajouter à `backend/tests/test_cv_import.py` :

```python
def test_parse_headerless_resume_is_split_into_sections() -> None:
    text = """Jean Dupont
Data Analyst
jean.dupont@example.com
+33 6 12 34 56 78
Analyste data orienté produit, passionné par la donnée.
Data Analyst — Acme
2019 - 2022
- Construit des dashboards
Master MIAGE — Université Paris
2018 - 2020
Python, SQL, dbt
Français (C1), Anglais (B2)
"""
    result = parse_resume(_blocks(text))
    content = result.content

    assert content.summary.startswith("Analyste data")
    assert [experience.title for experience in content.experiences] == ["Data Analyst"]
    assert content.experiences[0].company == "Acme"
    assert content.experiences[0].start_date == "2019"
    assert content.experiences[0].end_date == "2022"
    assert [education.degree for education in content.education] == ["Master MIAGE"]
    assert [skill.name for skill in content.skills] == ["Python", "SQL", "dbt"]
    assert [language.name for language in content.languages] == ["Français", "Anglais"]
    assert any("Sections non détectées" in warning for warning in result.warnings)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_cv_import.py::test_parse_headerless_resume_is_split_into_sections -v`
Expected: FAIL (expériences/formation vides, tout dans `summary`).

- [ ] **Step 3: Ajouter les constantes et helpers heuristiques**

Juste après la fonction `_parse_entries` (qui se termine par `return entries`) et avant `def parse_resume`, insérer :

```python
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
```

- [ ] **Step 4: Brancher le fallback dans `parse_resume`**

Remplacer le bloc de construction des expériences/formation (depuis `experiences = [` jusqu'à la fin de la compréhension `education = [...]`, juste avant `skills = [`) par :

```python
    header_seen = any(sections[key] for key in _SECTION_KEYS if key != "basics")
    heuristic_used = False
    if header_seen:
        experience_entries = _parse_entries(sections["experiences"])
        education_entries = _parse_entries(sections["education"])
    else:
        (
            inferred_summary,
            experience_entries,
            education_entries,
            inferred_skills,
            inferred_languages,
        ) = _infer_content(
            [line for line in identity_lines if line and line != name_line and line != headline]
        )
        if not sections["summary"]:
            sections["summary"] = inferred_summary
        if not sections["skills"]:
            sections["skills"] = inferred_skills
        if not sections["languages"]:
            sections["languages"] = inferred_languages
        heuristic_used = bool(
            experience_entries or education_entries or inferred_skills or inferred_languages
        )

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
```

- [ ] **Step 5: Empêcher le « tout dans Profil »**

Remplacer :

```python
    summary = _clean(" ".join(sections["summary"]))
    if not summary:
        leftover = [
            line
            for line in header_lines
```

par :

```python
    summary = _clean(" ".join(sections["summary"]))
    if not summary and header_seen:
        leftover = [
            line
            for line in identity_lines
```

(Garder le reste de la liste `leftover` inchangé.)

- [ ] **Step 6: Ajouter l'avertissement heuristique**

Dans le bloc des avertissements, après la ligne :

```python
    if not experiences and not education:
        warnings.append("Aucune expérience ni formation détectée : vérifiez le contenu.")
```

ajouter :

```python
    if heuristic_used:
        warnings.append(
            "Sections non détectées : structuration automatique approximative. Vérifiez le contenu."
        )
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `cd backend && pytest tests/test_cv_import.py -q`
Expected: PASS (nouveau test + Task 1 + tests existants).

- [ ] **Step 8: Lint**

Run: `cd backend && ruff check app/services/cv_import.py tests/test_cv_import.py`
Expected: `All checks passed!` (sinon corriger; pas de `# noqa` inutile).

- [ ] **Step 9: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add backend/app/services/cv_import.py backend/tests/test_cv_import.py
git commit -m "feat(cv): split headerless imported resumes into sections heuristically"
```

---

### Task 3: Contenu d'exemple réaliste pour les vignettes

**Files:**
- Create: `frontend/lib/cv-sample.ts`
- Test: `frontend/tests/cv-sample.test.ts`

**Interfaces:**
- Produces: `SAMPLE_RESUME_CONTENT: ResumeContent` (importé par Task 4)

- [ ] **Step 1: Write the failing test**

Créer `frontend/tests/cv-sample.test.ts` :

```typescript
import { describe, expect, it } from "vitest";

import { SAMPLE_RESUME_CONTENT } from "../lib/cv-sample";

describe("SAMPLE_RESUME_CONTENT", () => {
  it("covers every section so thumbnails look like real resumes", () => {
    expect(SAMPLE_RESUME_CONTENT.basics.first_name).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.basics.last_name).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.basics.headline).toBeTruthy();
    expect(SAMPLE_RESUME_CONTENT.summary.length).toBeGreaterThan(20);
    expect(SAMPLE_RESUME_CONTENT.experiences.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.experiences[0].achievements.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.education.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.skills.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.languages.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.interests.length).toBeGreaterThan(0);
    expect(SAMPLE_RESUME_CONTENT.qualities.length).toBeGreaterThan(0);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm run test -- tests/cv-sample.test.ts`
Expected: FAIL (module `../lib/cv-sample` introuvable).

- [ ] **Step 3: Create the sample content**

Créer `frontend/lib/cv-sample.ts` :

```typescript
import type { ResumeContent } from "@/lib/cv-api";

export const SAMPLE_RESUME_CONTENT: ResumeContent = {
  basics: {
    first_name: "Camille",
    last_name: "Martin",
    headline: "Product Manager",
    email: "camille.martin@example.com",
    phone: "+33 6 12 34 56 78",
    address: "12 rue de Rivoli",
    city: "Paris",
    country: "France",
    linkedin_url: "linkedin.com/in/camille-martin",
    website: "",
    birth_date: null,
    nationality: "Française",
    driving_license: "B",
    marital_status: "",
  },
  summary:
    "Product Manager orientée data avec 6 ans d'expérience. " +
    "J'accompagne des équipes produit de la discovery au lancement, en m'appuyant " +
    "sur la donnée pour prioriser et mesurer l'impact.",
  experiences: [
    {
      title: "Product Manager",
      company: "Acme",
      location: "Paris, France",
      start_date: "2019-09",
      end_date: null,
      current: true,
      description: "",
      achievements: [
        "Piloté la roadmap de la plateforme B2B (+35 % d'activation)",
        "Structuré une équipe produit de 8 personnes",
      ],
    },
    {
      title: "Data Analyst",
      company: "Beta SAS",
      location: "Lyon, France",
      start_date: "2017-01",
      end_date: "2019-08",
      current: false,
      description: "",
      achievements: ["Automatisé le reporting mensuel (gain de 2 jours/mois)"],
    },
  ],
  education: [
    {
      degree: "Master Marketing",
      school: "Université Lyon",
      location: "Lyon, France",
      start_date: "2015-09",
      end_date: "2017-06",
      current: false,
      description: "",
    },
  ],
  skills: [
    { name: "Roadmap", level: 5, category: "Produit" },
    { name: "SQL", level: 4, category: "Data" },
    { name: "Figma", level: 4, category: "Design" },
    { name: "Python", level: 3, category: "Data" },
  ],
  languages: [
    { name: "Français", level: "Langue maternelle" },
    { name: "Anglais", level: "B2" },
  ],
  certifications: [
    { name: "Professional Scrum Product Owner", issuer: "Scrum.org", date: "2021", url: "" },
  ],
  interests: [{ name: "Lecture" }, { name: "Course à pied" }],
  qualities: ["Rigoureuse", "Autonome", "Pédagogue"],
  custom_sections: [],
};
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm run test -- tests/cv-sample.test.ts`
Expected: PASS.

- [ ] **Step 5: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add frontend/lib/cv-sample.ts frontend/tests/cv-sample.test.ts
git commit -m "feat(cv): add realistic sample content for template thumbnails"
```

---

### Task 4: Vignette = vrai mini-CV et intégration dans la galerie

**Files:**
- Modify: `frontend/components/cv/resume-preview.tsx` (prop `decorative`)
- Create: `frontend/components/cv/template-thumbnail.tsx`
- Modify: `frontend/app/(dashboard)/cv/page.tsx` (remplacer `TemplateThumb`/`Bar`)

**Interfaces:**
- Consumes: `SAMPLE_RESUME_CONTENT` (Task 3), `ResumePreview`
- Produces: `TemplateThumbnail({ templateKey, accentColor, fontFamily })`

- [ ] **Step 1: Ajouter la prop `decorative` à `ResumePreview`**

Dans `frontend/components/cv/resume-preview.tsx`, ajouter à `ResumePreviewProps` :

```typescript
  photoUrl?: string | null;
  decorative?: boolean;
};
```

Dans `function ResumePreviewSheet({ ... photoUrl })`, ajouter `decorative = false,` à la déstructuration (après `photoUrl,`).

Remplacer le retour de `ResumePreviewSheet` :

```tsx
    <article
      aria-label="Aperçu du CV"
      className="w-[820px] shrink-0 overflow-hidden rounded-lg bg-white text-[#1F2937] shadow-xl ring-1 ring-black/5"
```

par :

```tsx
    <article
      aria-label={decorative ? undefined : "Aperçu du CV"}
      aria-hidden={decorative || undefined}
      className="w-[820px] shrink-0 overflow-hidden rounded-lg bg-white text-[#1F2937] shadow-xl ring-1 ring-black/5"
```

- [ ] **Step 2: Créer `TemplateThumbnail`**

Créer `frontend/components/cv/template-thumbnail.tsx` :

```tsx
"use client";

import { ResumePreview } from "@/components/cv/resume-preview";
import type { CvTemplateKey } from "@/lib/cv-api";
import { SAMPLE_RESUME_CONTENT } from "@/lib/cv-sample";

type TemplateThumbnailProps = {
  templateKey: CvTemplateKey;
  accentColor: string;
  fontFamily: "helvetica" | "georgia" | "calibri";
};

export function TemplateThumbnail({
  templateKey,
  accentColor,
  fontFamily,
}: TemplateThumbnailProps) {
  return (
    <div
      className="relative aspect-[210/297] w-full select-none overflow-hidden rounded-md border border-border bg-white"
      aria-hidden
    >
      <div className="pointer-events-none absolute inset-x-0 top-0 origin-top-left">
        <ResumePreview
          content={SAMPLE_RESUME_CONTENT}
          templateKey={templateKey}
          accentColor={accentColor}
          fontFamily={fontFamily}
          language="fr"
          decorative
        />
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Intégrer la vignette dans `cv/page.tsx`**

En haut du fichier, ajouter l'import :

```typescript
import { TemplateThumbnail } from "@/components/cv/template-thumbnail";
```

Remplacer l'usage :

```tsx
                            <TemplateThumb template={template} />
```

par :

```tsx
                            <TemplateThumbnail
                              templateKey={template.key}
                              accentColor={template.default_accent}
                              fontFamily={template.default_font}
                            />
```

- [ ] **Step 4: Supprimer le code mort**

Dans `frontend/app/(dashboard)/cv/page.tsx`, supprimer entièrement les fonctions `Bar` et `TemplateThumb` (composants de vignettes en barres grises). Vérifier qu'aucune autre référence ne subsiste :

Run: `cd frontend && grep -n "TemplateThumb\|function Bar" "app/(dashboard)/cv/page.tsx"`
Expected: aucune sortie.

- [ ] **Step 5: Typecheck et lint**

Run: `cd frontend && npm run typecheck && npm run lint`
Expected: aucune erreur (corriger imports/variables inutilisés s'il y en a).

- [ ] **Step 6: Tests unitaires front**

Run: `cd frontend && npm run test`
Expected: PASS (dont `cv-sample.test.ts`).

- [ ] **Step 7: Vérification visuelle/e2e (recommandé)**

Les vignettes sont `aria-hidden`, donc `getByRole("article", { name: /aperçu du cv/i })`
ne doit matcher que l'aperçu principal. Si Playwright est disponible :

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts`
Expected: PASS. Sinon, vérifier manuellement `npm run dev` → `/cv` → galerie affichant
12 mini-CV lisibles (texte, sections), et non des barres grises.

- [ ] **Step 8: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add frontend/components/cv/resume-preview.tsx \
  frontend/components/cv/template-thumbnail.tsx \
  "frontend/app/(dashboard)/cv/page.tsx"
git commit -m "feat(cv): render real mini-CV thumbnails in the template gallery"
```

---

### Task 5: Vérification finale et non-régression

**Files:** aucun (vérification)

- [ ] **Step 1: Backend complet**

Run: `cd backend && pytest tests/test_cv_import.py -q && ruff check app/services/cv_import.py`
Expected: PASS + `All checks passed!`

- [ ] **Step 2: Frontend complet**

Run: `cd frontend && npm run typecheck && npm run lint && npm run test`
Expected: PASS.

- [ ] **Step 3: Contrôle manuel des critères d'acceptation**

- Galerie : 12 vignettes montrant un vrai mini-CV (nom, titre, sections visibles).
- Sélection d'un modèle : l'aperçu principal change (comportement inchangé).
- Import d'un CV sans titres : l'aperçu montre Profil / Expériences / Formation /
  Compétences / Langues séparés + avertissement « Sections non détectées ».

---

## Self-Review (effectuée)

- **Couverture spec** : §3 vignettes → Tasks 3-4 ; §4.1 titres/alias/basics → Task 1 ;
  §4.2 fin du bloc + §4.3 heuristique + §4.4 avertissement → Task 2 ; §6 tests → inclus.
- **Placeholders** : aucun TBD/TODO ; code complet fourni.
- **Cohérence des types** : `_infer_content` renvoie
  `(summary_lines, experience_entries, education_entries, skill_lines, language_lines)`,
  consommé exactement ainsi dans Task 2 Step 4 ; `SAMPLE_RESUME_CONTENT: ResumeContent`
  utilisé tel quel dans `TemplateThumbnail` ; `decorative?: boolean` ajouté et passé.
