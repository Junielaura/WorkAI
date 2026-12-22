# Correctifs import : scission entrées, titre combiné, caps — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fermer les 5 écarts prouvés de l'audit import : formations fusionnées (2e perdue), titre combiné « Formation et certifications » qui avale les certifications, titres d'entrées virgule/tiret non scindés, émetteur de certification vide, et crash potentiel >20 entrées sans warning.

**Architecture:** Backend uniquement, `backend/app/services/cv_import.py` : `_is_new_entry`/`_looks_like_bare_title` scindent dès que l'entrée courante est datée ; `_split_entry_heading` accepte virgule et tiret espacé ; alias combiné routé vers un bloc `combined` classé entrée par entrée (mot-clé diplôme → éducation, sinon certification) ; `_parse_certification` scinde avant de retirer l'URL ; caps défensifs 20/20/10 avec warnings dans `parse_resume`.

**Tech Stack:** Python 3.12, pytest, ruff, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-import-entry-splitting-design.md`

## Global Constraints

- Parseur déterministe, aucun LLM ; warnings existants inchangés (les caps ajoutent un warning, ne retirent rien).
- Seuls fichiers touchés : `backend/app/services/cv_import.py`, `backend/tests/test_cv_import.py` (Task 1+2). Aucun changement frontend/API/schéma.
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée).

---

### Task 1: Scission des entrées, titre combiné, titres virgule/tiret, émetteur certif

**Files:**
- Modify: `backend/app/services/cv_import.py` (`_split_entry_heading` ~l.410, `_parse_certification` ~l.602, `_is_new_entry` ~l.631, `_looks_like_bare_title` ~l.645, alias combinés l.213-214, boucle de parse `parse_resume`)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes: `_DEGREE_KEYWORDS`, `_parse_entries`, `_split_entry_heading(text) -> (title, company, location)`, `_parse_certification(item) -> Certification`, `_URL_RE`/`_WEBSITE_BARE_RE`, `_parse_dates`, `_strip_dates`.
- Produces: signatures inchangées. Comportements nouveaux couverts par les tests du Step 1.

- [ ] **Step 1: Tests RED**

Ajouter à `backend/tests/test_cv_import.py` :

```python
def test_consecutive_education_entries_are_split():
    result = parse_resume([ExtractedBlock(
        "Sophie Lambert\nFORMATION\n"
        "Master Marketing Digital — HES-SOI Paris\n2013 – 2015\n"
        "Licence Économie — Université Paris Nanterre\n2010 – 2013"
    )])
    education = result.content.education
    assert [e.degree for e in education] == ["Master Marketing Digital", "Licence Économie"]
    assert education[0].start_date == "2013" and education[0].end_date == "2015"
    assert education[1].start_date == "2010" and education[1].end_date == "2013"

def test_combined_education_certifications_heading_splits_entries():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nFORMATION ET CERTIFICATIONS\n"
        "Master Info — Univ X\n2018 – 2020\nPMP — PMI\n2022"
    )])
    content = result.content
    assert [e.degree for e in content.education] == ["Master Info"]
    assert [(c.name, c.issuer) for c in content.certifications] == [("PMP", "PMI")]

def test_entry_heading_comma_and_hyphen_separated():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDéveloppeur, Acme, Paris\n01/2020 - Présent\nDev backend\n"
        "Technicien - FixIt - Lyon\n2018 – 2019\nRéparations"
    )])
    experiences = result.content.experiences
    assert (experiences[0].title, experiences[0].company, experiences[0].location) == ("Développeur", "Acme", "Paris")
    assert (experiences[1].title, experiences[1].company, experiences[1].location) == ("Technicien", "FixIt", "Lyon")

def test_certification_issuer_split_before_url_consumption():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nCERTIFICATIONS\nPSPO II — Scrum.org\nGoogle Analytics Individual"
    )])
    certs = result.content.certifications
    assert (certs[0].name, certs[0].issuer) == ("PSPO II", "Scrum.org")
    assert certs[1].name == "Google Analytics Individual"
```

Run: `cd backend && pytest tests/test_cv_import.py -v`
Expected: FAIL sur les 4 nouveaux tests (vérifier que l'audit complet `test_audit_sample_is_fully_structured` existant reste vert après implémentation — il assimile la 2e formation, donc il doit aussi passer).

- [ ] **Step 2: Scission après entrée datée (`_is_new_entry`, `_looks_like_bare_title`)**

Dans `_is_new_entry`, après le calcul de `parts` existant, ajouter avant les conditions actuelles :

```python
    if current["start_date"] and len(parts) >= 2:
        return True
```

Dans `_looks_like_bare_title`, remplacer la garde initiale :

```python
    if current is None or not (current["achievements"] or current["description"]):
        return False
```

par :

```python
    if current is None or not (
        current["achievements"] or current["description"] or current["start_date"]
    ):
        return False
```

- [ ] **Step 3: Titres virgule/tiret (`_split_entry_heading`)**

Élargir le regex de scission pour inclure la virgule et le tiret-hyphen espacé, avec garde (≤3 morceaux après scission virgule/tiret, sinon comportement actuel) :

```python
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
```

Vérifier qu'aucun test existant ne casse (les titres avec virgules internes descriptives restent en un seul morceau si >3 parties).

- [ ] **Step 4: Émetteur certification (`_parse_certification`)**

Réordonner : scinder le titre **avant** de retirer l'URL (cause racine prouvée : `_URL_RE` consommant « Scrum.org » avant la scission). Nouvelle logique :

```python
def _parse_certification(item: str) -> Certification:
    url_match = _URL_RE.search(item) or _WEBSITE_BARE_RE.search(item)
    url = url_match.group(0) if url_match else ""
    start, _, _ = _parse_dates(item)
    stripped = _strip_dates(item)
    title, rest, _loc = _split_entry_heading(stripped)
    name = (title or stripped).strip(" ,—–-")
    issuer = rest.strip(" ,—–-")
    if url:
        # Retirer l'URL des champs texte si elle y subsiste.
        name = _clean(name.replace(url, " ")).strip(" ,—–-")
        issuer = _clean(issuer.replace(url, " ")).strip(" ,—–-")
    stripped_clean = _clean(re.sub(r"\(\s*\)", " ", name))
    return Certification(
        name=_truncate(stripped_clean, 255),
        issuer=_truncate(issuer, 255),
        date=start,
        url=_truncate(url, 255),
    )
```

Adapter si les regex/variables actuelles diffèrent légèrement ; le comportement visé : « PSPO II — Scrum.org » → name `PSPO II`, issuer `Scrum.org` (même si `Scrum.org` matche aussi l'URL — dans ce cas l'issuer garde la chaîne d'origine avant retrait, le champ url peut rester vide ou contenir le domaine, sans importance métier).

- [ ] **Step 5: Titre combiné éducation/certifications**

1. Retirer `"formation et certifications"` et `"formations et certifications"` de `_RAW_SECTION_ALIASES`.
2. Ajouter une constante :

```python
_COMBINED_EDU_CERT_ALIASES = {"formation et certifications", "formations et certifications"}
```

3. Dans `_section_key`, après les matchings existants (exact + possessif + préfixe), si le normalisé (ou candidat délesté) est dans cet ensemble, retourner `("combined", None, remainder)`.
4. Dans la boucle de `parse_resume`, gérer `combined` comme les sections custom : collecter ses lignes dans `combined_lines: list[str]` (ne pas les mettre dans `sections`).
5. Après la boucle, avant la construction `education`/`certifications` :

```python
if combined_lines:
    for entry in _parse_entries(combined_lines):
        if not (entry["title"] or entry["company"]):
            continue
        folded_title = _fold(entry["title"])
        if any(keyword in folded_title for keyword in _DEGREE_KEYWORDS):
            education_entries.append(entry)
        else:
            combined_certifications.append(entry)
```

avec `combined_certifications` fusionnés ensuite dans la construction `certifications` : pour chaque entrée, `Certification(name=entry["title"], issuer=entry["company"], date=entry["start_date"])` via les mêmes `_truncate` (255). Les lignes du bloc combiné ne doivent apparaître ni en éducation ni en certifications en double.

6. Vérifier que `header_seen` (calculé sur `_SECTION_KEYS`) n'est pas cassé par l'absence de `combined` dans `_SECTION_KEYS` (il ne doit pas l'inclure ; le bloc combiné compte comme contenu via ses entrées classées).

- [ ] **Step 6: Vérifier**

Run: `cd backend && pytest tests/test_cv_import.py -v && ruff check app/services/cv_import.py tests/test_cv_import.py`
Expected: tous verts (nouveaux + existants, dont `test_audit_sample_is_fully_structured` qui doit maintenant voir 2 formations — l'ajuster si son assertion codifiait l'ancien bug, en le signalant).

- [ ] **Step 7: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: Caps défensifs + warnings, suite complète, rebuild backend

**Files:**
- Modify: `backend/app/services/cv_import.py` (construction `ResumeContent` dans `parse_resume` : plafonnage avant construction)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes Task 1 (comportements de scission). Produces: `parse_resume` ne lève plus `ValidationError` sur CVs volumineux ; warnings de plafonnage dans `ImportResult.warnings`.

- [ ] **Step 1: Tests RED**

```python
def test_experience_cap_warns_instead_of_crashing():
    lines = ["Jean Test", "EXPÉRIENCES"]
    for i in range(25):
        lines.append(f"Poste {i} — Entreprise {i}")
        lines.append(f"01/{1995 + i} - 12/{1995 + i}")
    result = parse_resume([ExtractedBlock("\n".join(lines))])
    assert len(result.content.experiences) == 20
    assert any("20 premières" in w for w in result.warnings)
```

Note : les sections custom produites par le parseur sont bornées par le jeu d'alias (~8 titres distincts), donc le plafond custom 10 est défensif sans test de déclenchement naturel — le cap code reste appliqué, seul le test expériences fait foi.

Run: `cd backend && pytest tests/test_cv_import.py -v`
Expected: FAIL (crash ValidationError ou >20 entrées selon le chemin de scission actuel).

- [ ] **Step 2: Plafonnage dans `parse_resume`**

Juste avant `content = ResumeContent(...)`, ajouter :

```python
    if len(experiences) > 20:
        experiences = experiences[:20]
        warnings.append("Import volumineux : seules les 20 premières expériences ont été conservées.")
    if len(education) > 20:
        education = education[:20]
        warnings.append("Import volumineux : seules les 20 premières formations ont été conservées.")
    if len(custom_sections) > 10:
        custom_sections = custom_sections[:10]
        warnings.append("Import volumineux : seules les 10 premières sections personnalisées ont été conservées.")
```

(Le libellé exact du Step 1 fait foi pour la limite expériences ; les deux autres warnings suivent le même format.)

- [ ] **Step 3: Suite complète backend**

Run : `cd backend && pytest -q && ruff check app`
Expected : tout vert (compter les tests ; la suite complète inclut extraction, cv, photo).

- [ ] **Step 4: Rebuild backend (+ worker/beat même image) et smoke**

Run : `docker compose up -d --build backend worker beat` (retry unique si échec réseau build)
Smoke conteneur : rejouer le CV synthétique complet de l'audit (même texte que `test_audit_sample_is_fully_structured`) via `parse_resume(extract_blocks(...))` sur blocs directs et vérifier : 2 formations, skills 6, langues 3, certs 2 avec issuer Scrum.org pour PSPO II. Contrôles HTTP : `/cv` 200, `/health` 200.

- [ ] **Step 5: Rapport + (Désactivé) Commit**

Écrire le rapport demandé par le contrôleur. Ne pas commiter.
