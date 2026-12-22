# Phase 1 — Fiabilité de l'import (9 correctifs) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fermer les angles morts prouvés de l'import : faux téléphones (plages de dates), dates flèche/slash incomplètes, alias manquants, naissance tronquée, adresse mono-ligne/pays fermés, noms longs/particules, ordre DOCX cassé, formes DOCX non lues, PDF 3 colonnes/page mixte, photo heuristique aveugle.

**Architecture:** Backend uniquement. `cv_import.py` : sélection de téléphone parmi candidats (≥9 chiffres ou `+`, plages de dates exclues), séparateurs de dates `→`/`>` et plage `AAAA/AAAA`, alias ajoutés, naissance complète `YYYY-MM-DD`, adresse multi-lignes + pays libre, `_looks_like_name` élargi. `extraction.py` : `_extract_docx` en ordre document (p/tbl enfants du corps, zones de texte et formes `a:t` au fil de l'eau, tableaux d'en-tête/pied), `_pdf_page_text` 3 colonnes, OCR additionnel si page mixte, `extract_photo` préférant portrait/première page.

**Tech Stack:** Python 3.12, pytest, ruff, PyMuPDF, python-docx/lxml, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-import-reliability-design.md`

## Global Constraints

- Parseur déterministe, aucun LLM ; warnings existants inchangés.
- Aucune dépendance Python nouvelle. Fichiers touchés : `backend/app/services/cv_import.py`, `backend/app/services/extraction.py`, tests backend associés (+ frontend uniquement si la compatibilité date de naissance complète l'exige, à signaler).
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée).

---

### Task 1: Parseur — téléphone, dates, alias, naissance, adresse, noms

**Files:**
- Modify: `backend/app/services/cv_import.py` (`_PHONE_RE` l.22 et sélection téléphone dans `parse_resume`, `_DATE_RANGE_RE` l.29-34, tables d'alias l.133-250, `_parse_birth_date`, bloc adresse ~l.900, `_looks_like_name` ~l.455)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes: `_DATE_RANGE_RE`, `_normalize_date_text`, `_parse_dates`, `_looks_like_name`, tables d'alias existantes.
- Produces: signatures inchangées ; `basics.phone` ne contient plus jamais une plage de dates ; `basics.birth_date` peut valoir `YYYY-MM-DD`.

- [ ] **Step 1: Tests RED**

Ajouter à `backend/tests/test_cv_import.py` :

```python
def test_phone_prefers_real_number_over_date_range():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDev chez Acme\n2019 - 2022\n06 12 34 56 78"
    )])
    assert result.content.basics.phone == "06 12 34 56 78"

def test_arrow_and_slash_date_ranges_have_end_dates():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nEXPÉRIENCES\nDev chez Acme\n01/2020 → 12/2022\nFormation chez X\n2020/2022"
    )])
    exp = result.content.experiences
    assert exp[0].start_date == "2020-01" and exp[0].end_date == "2022-12"
    assert exp[1].start_date == "2020" and exp[1].end_date == "2022"

def test_new_section_aliases_route_directly():
    result = parse_resume([ExtractedBlock(
        "Jean Test\nSTACK TECHNIQUE\nGo, Rust\nEXECUTIVE SUMMARY\nProfil international.\n"
        "LANGUES PARLÉES\nAnglais : courant"
    )])
    content = result.content
    assert {s.name for s in content.skills} >= {"Go", "Rust"}
    assert "international" in content.summary
    assert [lang.name for lang in content.languages] == ["Anglais"]

def test_full_birth_date_and_multiline_address_and_free_country():
    result = parse_resume([ExtractedBlock(
        "Jean Test\n12 rue des Lilas\nBâtiment B\n75011 Paris, Maroc\nNé le 14/03/1991"
    )])
    basics = result.content.basics
    assert basics.birth_date == "1991-03-14"
    assert basics.country == "Maroc"
    assert "Bâtiment B" in basics.address

def test_long_and_particle_names_recognized():
    result = parse_resume([ExtractedBlock("Ludwig van Beethoven\nCompositeur\nPROFIL\nGénie.")])
    basics = result.content.basics
    assert basics.first_name == "Ludwig"
    assert basics.last_name == "van Beethoven"
```

Run: `cd backend && pytest tests/test_cv_import.py -v`
Expected: FAIL sur les nouveaux tests (phone = plage de dates, end=None, skills vides, naissance 1991-03, nom perdu).

- [ ] **Step 2: Téléphone — sélection parmi candidats**

Remplacer le `phone_match = _PHONE_RE.search(full_text)` unique (dans `parse_resume`) par :

```python
phone_candidates = [m.group(0) for m in _PHONE_RE.finditer(full_text)]
phone = ""
for candidate in phone_candidates:
    digits = re.sub(r"\D", "", candidate)
    if len(digits) < 9 and not candidate.startswith("+"):
        continue
    if _DATE_RANGE_RE.fullmatch(candidate.strip()):
        continue
    phone = _truncate(_clean(candidate), 64)
    break
```

Utiliser `phone` ensuite dans la construction `Basics` (remplacer `phone_match.group(0) if phone_match else ""`).

- [ ] **Step 3: Dates flèche + plage slash**

Modifier `_DATE_RANGE_RE` : séparateur `\s*[-–—→>]\s*` et alternative plage slash ajoutée en tête d'alternative :

```python
_DATE_RANGE_RE = re.compile(
    r"(?P<sy>(?:19|20)\d{2})(?:[-/](?P<sm>1[0-2]|0?[1-9]))?\s*(?:[-–—→>]|/)\s*"
    r"(?:(?P<ey>(?:19|20)\d{2})(?:[-/](?P<em>1[0-2]|0?[1-9]))?"
    r"|(?P<cur>présent|present|aujourd'hui|en cours|current))",
    re.I,
)
```

Vérifier en test que `_normalize_date_text` ne transforme pas « 2020/2022 » en « 2022-01 » (le motif mois/année exige 1-2 chiffres avant le slash ; « 2020/2022 » ne doit pas matcher — si un cas limite casse, ajouter la garde dans `_normalize_date_text` pour exclure les `AAAA/AAAA` et le signaler). La plage slash pure `2020/2022` doit produire start=2020, end=2022.

- [ ] **Step 4: Alias ajoutés**

Ajouter aux tables brutes existantes (formes accentuées comme les entrées actuelles) :

- skills : `"hard skills"`, `"stack technique"`, `"outils techniques"`, `"it skills"`, `"core competencies"`, `"technical expertise"`, `"environnement technique"`
- summary : `"executive summary"`, `"professional summary"`, `"profil personnel"`, `"présentation personnelle"`
- languages : `"langues parlées"`, `"language proficiency"`
- certifications : `"attestations"`, `"certifications et licences"`
- interests : `"passions"`, `"activités"`
- qualities : `"personnalité"`, `"atouts personnels"`
- education : `"formation continue"`, `"parcours scolaire"`, `"études et formations"`

- [ ] **Step 5: Naissance complète + adresse multi-lignes/pays libre + noms**

a) `_parse_birth_date` : la branche complète retourne `f"{année}-{mois:02d}-{jour:02d}"` ; les autres branches inchangées. Vérifier la compatibilité frontend (éditeur page.tsx ~l.1322 sélecteur de dates ; `formatCvDate` dans cv-templates.ts) : si la forme longue casse un affichage, corriger minimalement le frontend concerné et le signaler dans le rapport (seul fichier frontend autorisé dans ce cas).

b) Adresse : dans le bloc identité de `parse_resume`, avant la ligne code-postal, collecter les lignes d'identité consécutives non-consommées (ni nom, ni headline, ni contact/méta) comme préfixe d'adresse joint par `, ` ; la ligne code-postal garde son rôle (ville/pays). Pays libre : remplacer la liste fermée de `_CITY_COUNTRY_RE` par `([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ' -]{1,50})\s*,\s*([A-ZÀ-Ÿ][a-zà-ÿ]+(?:\s+[A-ZÀ-Ÿ][a-zà-ÿ]+){0,2})` appliqué uniquement aux lignes d'identité ≤80 caractères (garde anti-capture de prose).

c) `_looks_like_name` : ≤6 mots, ≤80 caractères ; mots-outils minuscules tolérés dans {de, du, des, van, von, der, den, ter, la, le, bin, ibn} si ≥2 mots capitalisés (première lettre majuscule, inchangée pour les autres).

- [ ] **Step 6: Vérifier**

Run: `cd backend && pytest tests/test_cv_import.py -v && ruff check app/services/cv_import.py tests/test_cv_import.py`
Expected : tous verts. Signaler tout test préexistant ajusté.

- [ ] **Step 7: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: Extraction — ordre DOCX, formes, PDF 3 colonnes/mixte, photo portrait

**Files:**
- Modify: `backend/app/services/extraction.py` (`_extract_pdf`, `_pdf_page_text`, `_find_column_gutter`, `_extract_docx`, `_docx_textbox_blocks`, `extract_photo`)
- Test: `backend/tests/test_extraction.py`

**Interfaces:**
- Consumes: `qn("w:txbxContent")` existant ; `page.get_images(full=True)` et `page.get_image_rects`/`get_drawings` si utile ; `document.inline_shapes` python-docx pour les dimensions DOCX.
- Produces : `extract_blocks` inchangé en signature ; ordre des blocs = ordre document (paragraphes/tableaux/zones/formes entrelacés) ; `extract_photo` même signature, sélection portrait-première-page en PDF.

- [ ] **Step 1: Tests RED**

Ajouter à `backend/tests/test_extraction.py` :

```python
def test_docx_sidebar_table_order_preserved(tmp_path):
    from docx import Document
    document = Document()
    table = document.add_table(rows=1, cols=1)
    table.rows[0].cells[0].paragraphs[0].add_run("CONTACT_SIDEBAR")
    document.add_paragraph("CORPS_INTRO")
    document.add_paragraph("EXPÉRIENCES")
    path = tmp_path / "cv.docx"
    document.save(str(path))
    texts = [b.text for b in extraction.extract_blocks(path, ".docx")]
    joined = "\n".join(texts)
    assert joined.index("CONTACT_SIDEBAR") < joined.index("CORPS_INTRO")

def test_pdf_three_columns_order(tmp_path):
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 80), "COLGAUCHE")
    page.insert_text((220, 80), "COLCENTRE")
    page.insert_text((400, 80), "COLDROITE")
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    text = extraction.extract_blocks(path, ".pdf")[0].text
    assert text.index("COLGAUCHE") < text.index("COLCENTRE") < text.index("COLDROITE")

def test_photo_prefers_portrait_first_page(tmp_path):
    import fitz
    from tests.test_extraction import _png_bytes  # ou helper local équivalent existant
    doc = fitz.open()
    page = doc.new_page()
    # Paysage grand en premier, portrait plus petit ensuite : le portrait doit gagner.
    page.insert_image(fitz.Rect(40, 40, 340, 190), stream=_png_bytes(300, 150))
    page.insert_image(fitz.Rect(40, 220, 190, 420), stream=_png_bytes(150, 200))
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    result = extraction.extract_photo(path, ".pdf")
    assert result is not None
```

Adapter le dernier test au helper PNG existant du fichier (générer deux tailles via le helper si paramétrable, sinon deux helpers) et asserter via les octets/ext que l'image portrait a été choisie (comparer les octets retournés à ceux insérés, ou les dimensions via fitz sur les octets retournés).

Run: `cd backend && pytest tests/test_extraction.py -v`
Expected: FAIL (ordre sidebar après le corps, 3 colonnes entrelacées ou mal ordonnées, photo paysage choisie).

- [ ] **Step 2: DOCX en ordre document**

Réécrire `_extract_docx` :

1. En-têtes/pieds d'abord (inchangé) **plus leurs tableaux** : pour chaque part, paragraphes puis lignes de tableaux (`cell.text` par cellule) dans le bloc header/footer.
2. Corps : itérer `document.element.body.iterchildren()` :
   - tag `w:p` → texte du paragraphe (logique actuelle via l'objet paragraphe correspondant ; utiliser `docx.text.paragraph.Paragraph(element, document)` ou les runs `w:t` descendants) → bloc si non vide ;
   - tag `w:tbl` → bloc tableau (logique actuelle factorisée en helper `_docx_table_lines(table_element)`) ;
   - après chaque paragraphe/tableau, émettre les zones de texte/formes **descendantes** de cet élément (ordre interne), via le helper existant étendu :
     - `w:txbxContent` (déjà implémenté, dédup Choice/Fallback conservée) ;
     - paragraphes DrawingML `a:p` → texte `a:t` joint, hors zones déjà émises (dédup par texte exact global conservée).
3. Le second passage Fallback global de l'implémentation actuelle est conservé **après** le parcours ordonné (rattrapage des zones VML héritées, dédup inchangée).
4. Toute erreur sur zones/formes reste avalée (try/except existant) ; erreurs tableau/paragraphe : comportement actuel (propagation) inchangé.

- [ ] **Step 3: PDF 3 colonnes + page mixte**

a) `_pdf_page_text` : après échec du découpage 2 colonnes, tenter les triples de fractions [(0.30,0.60),(0.25,0.50),(0.33,0.66)] : bandes [0,s1],[s1,s2],[s2,width] (avec les marges 12px actuelles) ; accepté si chaque bande ≥2 blocs et blocs traversants totaux ≤1 ; ordre : bannières hautes (traversants au-dessus de la première ligne des bandes), puis gauche, centre, droite triés par y. Sinon fallback actuel (tri y/x global).

b) `_extract_pdf` : si la page a du texte natif non vide **et** une image ≥100×100 couvrant ≥15% de la surface de page **et** texte natif < 400 caractères → OCRiser, ajouter les lignes OCR absentes du natif (comparaison normalisée `strip().lower()`) dans un bloc séparé `locator=f"page {index} (ocr)"` après le bloc natif. Sinon comportement actuel (OCR seulement si texte vide).

- [ ] **Step 4: Photo portrait première page**

- PDF : collecter les candidats avec leur numéro de page ; trier par `(page_index == 0, portrait (h>=w), area)` décroissant (première clé = page 1 d'abord), garder le premier valide (taille/ext inchangés).
- DOCX : si `document.inline_shapes` non vide, préférer les formes portrait (height > width) parmi les parties media correspondantes ; sinon comportement actuel (plus lourd). Défensif : tout échec → fallback actuel.

- [ ] **Step 5: Vérifier**

Run: `cd backend && pytest tests/test_extraction.py tests/test_cv_import.py tests/test_cv.py -v && ruff check app/services/extraction.py tests/test_extraction.py`
Expected : tous verts. Noter : en CI sans tesseract, le test page mixte doit rester souple (assertion conditionnelle ou skip documenté, comme le test OCR existant).

- [ ] **Step 6: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Vérification finale + rebuild + smokes conteneur

**Files:**
- Aucune modification sauf correctif minimal si un gate échoue sur les Tasks 1-2 (à rapporter).

**Interfaces:** Consumes Tasks 1-2.

- [ ] **Step 1: Gates complètes**

Run backend : `cd backend && pytest && ruff check app`
Run frontend (régression, + compatibilité date complète si touché) : `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`
Expected : tout vert avec comptages exacts rapportés.

- [ ] **Step 2: Rebuild**

Run : `docker compose up -d --build backend worker beat` (retry unique si échec réseau build). Frontend rebuild seulement si Task 1 a touché le frontend pour compatibilité naissance.

- [ ] **Step 3: Smokes conteneur**

Dans `workai-backend-1` : (a) parse du CV complet de l'audit (3 exp, 2 formations, compétences, langues, certifs+issuer, téléphone réel malgré plage de dates dans le texte, naissance complète) ; (b) DOCX sidebar-en-tête : le contact précède le corps dans `extract_blocks` ; (c) PDF 3 colonnes synthétique : ordre gauche→centre→droite. Rapporter les sorties réelles.

- [ ] **Step 4: HTTP + rapport**

`curl` frontend `/cv` → 200, backend `/health` → 200. Écrire le rapport demandé par le contrôleur. Ne pas commiter.
