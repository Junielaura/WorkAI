# Correctifs import (titres possessifs, langues, OCR, text boxes) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fermer les 4 angles morts prouvés de l'import : titres possessifs (« MES COMPÉTENCES… ») perdus, langues fusionnées en un item, OCR inopérant sur PDF scannés (tesseract absent), zones de texte DOCX ignorées.

**Architecture:** Backend uniquement. `cv_import.py` : strip d'un token possessif initial avant matching d'alias + langues construites ligne par ligne. `extraction.py` : lecture des `w:txbxContent` DOCX (dédupliquée Choice/Fallback) + OCR `lang="eng+fra"` défensif. `Dockerfile` : `tesseract-ocr` + `tesseract-ocr-fra`. Aucun changement d'API ni de frontend.

**Tech Stack:** Python 3.12 (pytest, PyMuPDF `fitz`, python-docx/lxml), Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-import-fixes-design.md`

## Global Constraints

- Parseur déterministe, aucun LLM ; warnings existants inchangés.
- Aucune dépendance Python nouvelle (tesseract = paquets apt uniquement).
- Fichiers touchés uniquement : `backend/app/services/cv_import.py`, `backend/app/services/extraction.py`, `backend/Dockerfile`, `backend/tests/test_cv_import.py`, `backend/tests/test_extraction.py`.
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée).

---

### Task 1: Parseur — titres possessifs + langues par ligne

**Files:**
- Modify: `backend/app/services/cv_import.py` (`_section_key` ~l. 280-340 ; construction languages dans `parse_resume`)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes: helpers existants `_normalize_heading`, `_fold`, `_SECTION_ALIASES`, `_CUSTOM_ALIASES`, `_parse_language`, `_split_items`.
- Produces: signatures inchangées (`_section_key` retourne toujours `(key, custom_title, remainder)` ; `parse_resume` inchangé en signature).

- [ ] **Step 1: Tests RED**

Ajouter à `backend/tests/test_cv_import.py` (même style que les tests existants `parse_resume([ExtractedBlock(...)])`) :

```python
def test_possessive_headings_are_recognized():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nDéveloppeur\n"
        "MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum\n"
        "Mes expériences\nDéveloppeur chez Acme\n01/2020 - Présent"
    )])
    content = result.content
    assert {s.name for s in content.skills} >= {"Kubernetes", "AWS", "Terraform", "Scrum"}
    assert content.experiences and content.experiences[0].company == "Acme"

def test_languages_split_per_line():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nLANGUES\nFrançais : natif\nAnglais : courant (TOEIC 850)"
    )])
    languages = result.content.languages
    assert [lang.name for lang in languages] == ["Français", "Anglais"]
    assert languages[1].level == "TOEIC 850" or "TOEIC" in languages[1].level

def test_languages_split_inline_separators():
    result = parse_resume([ExtractedBlock(
        "Jean Dupont\nLANGUES\nAnglais, Espagnol"
    )])
    names = [lang.name for lang in result.content.languages]
    assert "Anglais" in names and "Espagnol" in names

def test_audit_sample_is_fully_structured():
    result = parse_resume([ExtractedBlock(
        "PROFIL\nKarim Haddad\nChef de projet IT\n"
        "Chef de projet rigoureux, 8 ans d'expérience en pilotage SI.\n"
        "EXPÉRIENCE PROFESSIONNELLE — Chef de projet chez NovaTech\n01/2019 – Présent\n"
        "- Pilotage migration cloud, budget 2M€\n"
        "MES COMPÉTENCES TECHNIQUES : Kubernetes, AWS, Terraform, Scrum\n"
        "FORMATION\nMaster Management de Projets — HEC Paris\n2015 – 2017\n"
        "LANGUES\nFrançais : natif\nAnglais : courant (TOEIC 850)"
    )])
    content = result.content
    assert (content.basics.first_name, content.basics.last_name) == ("Karim", "Haddad")
    assert content.basics.headline == "Chef de projet IT"
    assert content.experiences and content.experiences[0].company == "NovaTech"
    assert {s.name for s in content.skills} >= {"Kubernetes", "AWS", "Terraform", "Scrum"}
    assert [lang.name for lang in content.languages] == ["Français", "Anglais"]
    assert content.education and content.education[0].school == "HEC Paris"
    assert content.summary == "Chef de projet rigoureux, 8 ans d'expérience en pilotage SI."
```

Run: `cd backend && pytest tests/test_cv_import.py -v`
Expected: FAIL sur les nouveaux tests (skills vides, langues fusionnées).

- [ ] **Step 2: Titres possessifs dans `_section_key`**

Constante module-level près des alias :

```python
_POSSESSIVE_HEADING_PREFIXES = {"mes", "mon", "ma", "my", "les", "des"}
```

Dans `_section_key`, après le calcul de `normalized` (et avant les matchings existants), construire les candidats : la forme complète d'abord, puis — si le premier token normalisé est dans `_POSSESSIVE_HEADING_PREFIXES` — la forme sans ce token. Appliquer les trois chemins existants (exact, `:` déjà géré avant, préfixe gardé) **dans cet ordre sur chaque candidat** : d'abord la forme complète, puis la forme délestée. Le `remainder` doit provenir de la ligne nettoyée correspondante : quand le token possessif est retiré, décaler l'indice de token brut de +1 dans le mapping mots-normalisés → mots-bruts déjà utilisé par le préfixe (implémentation de la tâche précédente). Si le mapping brut est ambigu, retomber sur le reste normalisé (comportement dégradé accepté, rubric bascule prioritaire).

- [ ] **Step 3: Langues par ligne dans `parse_resume`**

Remplacer la construction actuelle :

```python
languages = [
    _parse_language(item)
    for item in _split_items(sections["languages"], split_slash=False)
    if item
][:20]
```

par :

```python
languages = [
    _parse_language(item)
    for line in sections["languages"]
    if line.strip()
    for item in re.split(r"[,;•·|]", line)
    if _clean(item)
][:20]
```

Vérifier que `_parse_language` gère « Français : natif » (niveau natif) et « Anglais : courant (TOEIC 850) » — ajuster les tests du Step 1 si le champ `level` diffère, sans changer `_parse_language` sauf bug prouvé.

- [ ] **Step 4: Vérifier**

Run: `cd backend && pytest tests/test_cv_import.py -v && ruff check app/services/cv_import.py tests/test_cv_import.py`
Expected: tous verts, aucun test préexistant modifié (sauf signalement explicite dans le rapport).

- [ ] **Step 5: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: Extraction — zones de texte DOCX + OCR eng+fra défensif

**Files:**
- Modify: `backend/app/services/extraction.py` (`_extract_docx`, `_ocr_pdf_page`)
- Test: `backend/tests/test_extraction.py`

**Interfaces:**
- Consumes: `docx` (python-docx) déjà importé ; `qn` depuis `docx.oxml.ns` (import local dans le helper pour ne pas peser l'import module).
- Produces: `_extract_docx` émet en plus des blocs `locator="textbox {n}"` ; signature publique `extract_blocks` inchangée.

- [ ] **Step 1: Tests RED**

Ajouter à `backend/tests/test_extraction.py` :

```python
def test_docx_textbox_content_is_extracted(tmp_path):
    from docx import Document
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    document = Document()
    document.add_paragraph("Jean Dupont")
    xml_text = (
        f'<w:txbxContent {nsdecls("w")}>'
        "<w:p><w:r><w:t>Coordonnées</w:t></w:r></w:p>"
        "<w:p><w:r><w:t>jean@exemple.com</w:t></w:r></w:p>"
        "</w:txbxContent>"
    )
    document.element.body.append(parse_xml(xml_text))
    path = tmp_path / "cv.docx"
    document.save(str(path))

    blocks = extraction.extract_blocks(path, ".docx")
    texts = [block.text for block in blocks]
    assert any("Coordonnées" in text for text in texts)
    assert any("jean@exemple.com" in text for text in texts)
    # Pas de doublon : la ligne n'apparaît qu'une fois dans l'ensemble des blocs.
    assert sum("jean@exemple.com" in text for text in texts) == 1

def test_ocr_pdf_page_never_raises(tmp_path):
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Texte natif")
    result = extraction._ocr_pdf_page(page)
    assert isinstance(result, str)
```

Run: `cd backend && pytest tests/test_extraction.py -v`
Expected: FAIL sur le test textbox (texte absent) ; le test OCR passe déjà (garde-fou).

- [ ] **Step 2: Extraction des zones de texte dans `_extract_docx`**

Après la boucle des tableaux (fin de `_extract_docx`), ajouter l'appel défensif :

```python
    try:
        blocks.extend(_docx_textbox_blocks(document))
    except Exception:  # noqa: BLE001 - les zones de texte sont un bonus, jamais bloquant
        pass
    return blocks
```

Helper (module-level) :

```python
def _docx_textbox_blocks(document: docx.Document) -> list[ExtractedBlock]:
    from docx.oxml.ns import qn

    def _under_fallback(element) -> bool:
        parent = element.getparent()
        while parent is not None:
            if str(parent.tag).endswith("}Fallback"):
                return True
            parent = parent.getparent()
        return False

    def _zone_text(element) -> str:
        lines = []
        for paragraph in element.iter(qn("w:p")):
            text = "".join(node.text or "" for node in paragraph.iter(qn("w:t"))).strip()
            if text:
                lines.append(text)
        return "\n".join(lines)

    zones = list(document.element.body.iter(qn("w:txbxContent")))
    ordered = [z for z in zones if not _under_fallback(z)] + [z for z in zones if _under_fallback(z)]
    blocks: list[ExtractedBlock] = []
    seen: set[str] = set()
    for zone in ordered:
        text = _zone_text(zone)
        if text and text not in seen:
            seen.add(text)
            blocks.append(ExtractedBlock(text=text, locator=f"textbox {len(blocks) + 1}"))
    return blocks
```

- [ ] **Step 3: OCR eng+fra défensif**

Remplacer le corps de `_ocr_pdf_page` :

```python
def _ocr_pdf_page(page: fitz.Page) -> str:
    """Try Tesseract OCR for a scanned page; return empty when unavailable."""
    try:
        try:
            textpage = page.get_textpage_ocr(lang="eng+fra")
        except TypeError:
            textpage = page.get_textpage_ocr()
        return page.get_text("text", textpage=textpage).strip()
    except Exception:  # noqa: BLE001 - OCR is optional at runtime
        return ""
```

- [ ] **Step 4: Vérifier**

Run: `cd backend && pytest tests/test_extraction.py tests/test_cv_import.py -v && ruff check app/services/extraction.py tests/test_extraction.py`
Expected: tous verts.

- [ ] **Step 5: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Image Docker (tesseract) + vérification finale + smokes réels

**Files:**
- Modify: `backend/Dockerfile` uniquement (plus correctif minimal éventuel des Tasks 1-2 si un gate échoue — à rapporter)

**Interfaces:**
- Consumes: Tasks 1-2 terminées. Produces: image backend avec `tesseract-ocr` + `tesseract-ocr-fra`.

- [ ] **Step 1: Dockerfile**

Ligne apt actuelle (~10) :

```
    && apt-get install -y --no-install-recommends build-essential libpq-dev curl antiword \
```

ajouter `tesseract-ocr tesseract-ocr-fra` dans la liste des paquets (même couche, même `--no-install-recommends`).

- [ ] **Step 2: Gates complètes**

Run backend : `cd backend && pytest -q && ruff check app`
Run frontend (régression) : `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`
Expected : tout vert (backend suite complète ; frontend inchangé mais revérifié).

- [ ] **Step 3: Rebuild backend + smokes conteneur**

Run : `docker compose up -d --build backend` (depuis `/home/laura/WorkAI` ; retry unique si échec réseau au build)
puis dans le conteneur rebuildé :

```bash
docker exec workai-backend-1 sh -c 'command -v tesseract && tesseract --list-langs 2>/dev/null | grep -i fra'
```

Smoke OCR réel : générer dans le conteneur un PDF **image seule** (fitz : page blanche + `insert_text` rendu en image via pixmap, ou `insert_image` d'un PNG contenant le texte — plus simple : rendre du texte en pixmap avec `fitz.Pixmap` puis l'insérer comme image pleine page, sans couche texte) et vérifier que `extract_blocks(path, ".pdf")` retourne du texte contenant le mot rendu (ex. « Dupont »). Si le rendu est trop dégradé pour OCR fiable, augmenter la taille de police/résolution jusqu'à lecture stable et le rapporter.

Smoke text-box réel : réutiliser le DOCX de test de la Task 2 via l'API d'import du conteneur (`extract_blocks` suffit) et confirmer le bloc « jean@exemple.com » présent une seule fois.

- [ ] **Step 4: Contrôles HTTP**

Run : `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:59124/cv` et `curl -s http://localhost:59123/health`
Expected : `200` / `200`.

- [ ] **Step 5: Rapport + (Désactivé) Commit**

Écrire le rapport demandé par le contrôleur (sorties des gates, smokes OCR/textbox avec résultats réels, adaptations). Ne pas commiter.
