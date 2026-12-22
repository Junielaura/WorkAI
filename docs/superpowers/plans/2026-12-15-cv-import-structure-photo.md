# Import structuré + photo automatique — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: You MUST use subagent-driven-development to implement this plan task-by-task (fresh subagent per task, review between tasks). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Corriger l'import « partiel » (tout dans « Profil ») par une détection de rubriques par préfixe + redistribution des sections vides + secours identité, et récupérer automatiquement la photo de profil d'un PDF/DOCX importé (aperçu en revue, upload après génération).

**Architecture:** Backend d'abord : `cv_import.py` (parseur) et `extraction.py` (nouvelle `extract_photo` best-effort PDF/DOCX) + `schemas.py`/`router.py` (`photo_base64`/`photo_extension` dans `ImportResult`). Frontend ensuite : l'assistant d'import affiche la vignette photo en revue et l'uploade après génération via l'endpoint existant. Aucun changement de rendu des modèles.

**Tech Stack:** Python 3.12 (pytest, PyMuPDF `fitz`, python-docx), Next.js/TypeScript (Playwright e2e), Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-import-structure-photo-design.md`

## Global Constraints

- Parseur déterministe, **aucun LLM** ; warnings honnêtes conservés (« Sections non détectées : structuration automatique approximative… » quand redistribution).
- Photo : PDF/DOCX uniquement (`.doc` = antiword texte, aucune image — limite assumée) ; jamais bloquante pour l'import (échec → `None`, l'import continue) ; limite 2 Mo alignée sur `PHOTO_MAX_BYTES` existant ; pas de transcodage.
- Aucune dépendance Python nouvelle (PyMuPDF et python-docx déjà présents).
- Fichiers touchés uniquement : `backend/app/services/cv_import.py`, `backend/app/services/extraction.py`, `backend/app/modules/cv/schemas.py`, `backend/app/modules/cv/router.py`, `backend/tests/test_cv_import.py`, `backend/tests/test_extraction.py`, `backend/tests/test_cv.py`, `frontend/lib/cv-api.ts`, `frontend/app/(dashboard)/cv/page.tsx`, `frontend/e2e/cv.spec.ts`.
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée).

---

### Task 1: Parseur — titres préfixe, redistribution des sections vides, secours identité

**Files:**
- Modify: `backend/app/services/cv_import.py` (`_section_key` l. 280-295 ; bloc `header_seen` l. 846-869 ; repli summary l. 925-938)
- Test: `backend/tests/test_cv_import.py`

**Interfaces:**
- Consumes: `_fold`, `_normalize_heading`, `_SECTION_ALIASES`, `_CUSTOM_ALIASES`, `_parse_entries`, `_infer_content(lines) -> (summary_lines, exp_entries, edu_entries, skill_lines, language_lines)`, `_looks_like_name`, `_is_meta_line`, `_has_date`.
- Produces: signatures inchangées (`parse_resume(blocks) -> ImportResult`). Task 3/4 ne dépendent que du comportement.

- [ ] **Step 1: Écrire les tests RED**

Ajouter à `backend/tests/test_cv_import.py` (adapter au style existant du fichier — helpers `parse_resume`/`ExtractedBlock` déjà utilisés) :

```python
def test_prefixed_headings_split_sections():
    blocks = [ExtractedBlock("EXPÉRIENCE PROFESSIONNELLE - Développeur Python chez Acme\n01/2020 - Présent\n- API FastAPI\nMES COMPÉTENCES\nPython, PostgreSQL, Docker\nPROFIL\nDéveloppeur senior.")]
    content = parse_resume(blocks).content
    assert content.experiences and content.experiences[0].company.startswith("Acme") or content.experiences[0].title
    assert {s.name for s in content.skills} >= {"Python", "PostgreSQL", "Docker"}
    assert "Développeur senior" in content.summary

def test_mixed_document_redistributes_summary_overflow():
    # Seul « Profil » est un titre exact ; les expériences datées sont derrière, sans titre reconnu.
    blocks = [ExtractedBlock("Amina Benali\nData Analyst\nPROFIL\nAnalyste rigoureuse.\nChef de projet data chez Beta\n03/2019 - 12/2021\n- Cadrage BI\nPython, SQL, Power BI")]
    result = parse_resume(blocks)
    content = result.content
    assert content.basics.first_name == "Amina"
    assert content.experiences, "les entrées datées doivent être redistribuées hors du résumé"
    assert "Cadrage BI" not in content.summary
    assert any("structuration automatique" in w for w in result.warnings)

def test_identity_rescued_from_summary_section():
    blocks = [ExtractedBlock("PROFIL\nJean Dupont\nDéveloppeur backend\nDéveloppeur passionné par les APIs.\nEXPÉRIENCES\nDéveloppeur chez Gamma\n01/2021 - Présent")]
    content = parse_resume(blocks).content
    assert content.basics.first_name == "Jean"
    assert content.basics.last_name == "Dupont"
    assert content.basics.headline == "Développeur backend"
    assert "Jean Dupont" not in content.summary
```

Run: `cd backend && pytest tests/test_cv_import.py -v`
Expected: FAIL (les 3 nouveaux tests).

- [ ] **Step 2: Détection de titre par préfixe dans `_section_key`**

Après le match exact existant (et le cas `:` existant inchangé), ajouter le préfixe d'alias, alias le plus long d'abord, frontière de mot exigée, garde anti-faux-positifs (ligne courte ou séparateur après l'alias dans la ligne nettoyée) :

```python
def _section_key(line: str) -> tuple[str, str | None, str] | None:
    cleaned = re.sub(r"^[\s•\-–*\d.)]+", "", line).strip()
    remainder = ""
    if ":" in cleaned:
        head, _, tail = cleaned.partition(":")
        if (
            _normalize_heading(head) in _SECTION_ALIASES
            or _normalize_heading(head) in _CUSTOM_ALIASES
        ):
            cleaned, remainder = head, tail.strip()
    normalized = _normalize_heading(cleaned)
    if normalized in _SECTION_ALIASES:
        return _SECTION_ALIASES[normalized], None, remainder
    if normalized in _CUSTOM_ALIASES:
        return "custom", _CUSTOM_ALIASES[normalized], remainder
    # NOUVEAU : préfixe d'alias (« EXPÉRIENCE PROFESSIONNELLE - Développeur chez Acme »)
    words = normalized.split()
    if 1 < len(words) <= 8:
        for alias in sorted([*_SECTION_ALIASES, *_CUSTOM_ALIASES], key=len, reverse=True):
            alias_words = alias.split()
            if words[: len(alias_words)] == alias_words:
                rest = " ".join(words[len(alias_words) :])
                raw_rest = cleaned[len(alias_words[0]) :]  # approx. : séparateur éventuel
                if rest and (len(words) <= 4 or re.match(r"^[^A-Za-zÀ-ÿ0-9]*[-—•|]", cleaned[len(alias) :])
                             or cleaned[len(alias) :].lstrip().startswith(("-", "—", "•", "|", ":"))):
                    remainder = re.sub(r"^[\s\-—•|:]+", "", cleaned.split(None, len(alias_words))[-1] if len(cleaned.split(None, len(alias_words))) > len(alias_words) else "").strip() \
                        if len(cleaned.split()) > len(alias_words) else rest
                    if alias in _SECTION_ALIASES:
                        return _SECTION_ALIASES[alias], None, remainder or rest
                    return "custom", _CUSTOM_ALIASES[alias], remainder or rest
                if not rest:
                    break
    return None
```

Note d'implémentation : si le calcul du `remainder` depuis la ligne d'origine s'avère fragile (accents/casse), utiliser `rest` normalisé uniquement quand la ligne nettoyée ne contient que des caractères couverts par `_normalize_heading` — le critère principal est le **changement de rubrique** ; le reste de ligne dégradé est acceptable tant que la rubrique bascule. Tester avec les cas du Step 1 et ajuster.

- [ ] **Step 3: Secours identité + redistribution (remplacer le gate `header_seen`)**

Dans `parse_resume`, après le calcul actuel de `name_line`/`headline` (l. 829-844) :

```python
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
        if line.strip() and line != name_line and len(line) <= 120 and not _has_date(line) and not _is_meta_line(line):
            headline = line
            sections["summary"].remove(line)
            break
```

Remplacer ensuite le bloc `header_seen` / `_infer_content` (l. 846-869) et le repli summary (l. 925-938) par :

```python
experience_entries = _parse_entries(sections["experiences"])
education_entries = _parse_entries(sections["education"])

leftover = [
    line for line in identity_lines
    if line != name_line and line != headline
    and "@" not in line and "http" not in line.lower()
    and not _is_meta_line(line)
    and not _POSTAL_RE.search(line)
    and not _CITY_COUNTRY_RE.match(line.strip())
]
pool = [line for line in (leftover + sections["summary"]) if line.strip()]

redistributed = False
if not experience_entries or not education_entries or not sections["skills"] or not sections["languages"]:
    inferred_summary, inferred_exp, inferred_edu, inferred_skills, inferred_langs = _infer_content(pool)
    if not experience_entries and inferred_exp:
        experience_entries = inferred_exp
        redistributed = True
    if not education_entries and inferred_edu:
        education_entries = inferred_edu
        redistributed = True
    if not sections["skills"] and inferred_skills:
        sections["skills"] = inferred_skills
        redistributed = True
    if not sections["languages"] and inferred_langs:
        sections["languages"] = inferred_langs
        redistributed = True
    if redistributed:
        sections["summary"] = inferred_summary
        heuristic_used = True
```

Puis `summary = _clean(" ".join(sections["summary"]))` (le repli actuel devient inutile si la redistribution a tourné ; sinon conserver le comportement actuel : si `summary` vide et qu'il reste des lignes pool non consommées, les joindre — garder l'ancien bloc en filet de sécurité après la redistribution).

Conserver : le warning « Sections non détectées… » existant quand `heuristic_used`.

- [ ] **Step 4: Vérifier**

Run: `cd backend && pytest tests/test_cv_import.py -v && ruff check app/services/cv_import.py tests/test_cv_import.py`
Expected: tous verts. Si un test préexistant codifiait l'ancien gate tout-ou-rien, l'ajuster minimalement et le signaler dans le rapport.

- [ ] **Step 5: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: Photo automatique backend (`extract_photo` + API)

**Files:**
- Modify: `backend/app/services/extraction.py` (ajout `extract_photo`), `backend/app/modules/cv/schemas.py` (`ImportResult` l. 224-226), `backend/app/modules/cv/router.py` (endpoint import l. 207-227)
- Test: `backend/tests/test_extraction.py`, `backend/tests/test_cv.py`

**Interfaces:**
- Consumes: `PHOTO_MAX_BYTES = 2 * 1024 * 1024` et extensions `.jpg/.jpeg/.png/.webp` (service.py:23-29 — recopier les constantes localement dans extraction.py pour éviter tout import circulaire).
- Produces: `extract_photo(path: Path, extension: str) -> tuple[bytes, str] | None` (octets, extension sans point : `"jpg"|"jpeg"|"png"|"webp"`) ; `ImportResult.photo_base64: str | None`, `photo_extension: str | None`. Task 3 (frontend) consomme ces deux champs.

- [ ] **Step 1: Écrire les tests RED (extraction photo)**

Dans `backend/tests/test_extraction.py`, ajouter un helper PNG minimal (zlib/struct, image unie 200×200) et les tests :

```python
def _png_bytes(width=200, height=200, rgb=(120, 130, 140)) -> bytes:
    import struct, zlib
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    raw = b"".join([b"\x00" + bytes(rgb) * width for _ in range(height)])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")

def test_extract_photo_pdf_largest_image(tmp_path):
    import fitz
    png = _png_bytes()
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Jean Dupont")
    page.insert_image(fitz.Rect(72, 100, 272, 300), stream=png)
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    result = extraction.extract_photo(path, ".pdf")
    assert result is not None
    data, ext = result
    assert ext in {"png", "jpg", "jpeg"}
    assert len(data) > 1000

def test_extract_photo_pdf_without_image_returns_none(tmp_path):
    import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Sans image")
    path = tmp_path / "cv.pdf"
    doc.save(str(path))
    assert extraction.extract_photo(path, ".pdf") is None

def test_extract_photo_docx(tmp_path):
    from docx import Document
    png_path = tmp_path / "photo.png"
    png_path.write_bytes(_png_bytes())
    document = Document()
    document.add_paragraph("Jean Dupont")
    document.add_picture(str(png_path))
    path = tmp_path / "cv.docx"
    document.save(str(path))
    result = extraction.extract_photo(path, ".docx")
    assert result is not None
    data, ext = result
    assert len(data) > 1000

def test_extract_photo_doc_returns_none(tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"fake")
    assert extraction.extract_photo(path, ".doc") is None
```

Et dans `backend/tests/test_cv.py`, un test API (suivre le style de `test_cv_import_accepts_doc` existant) : import du PDF généré ci-dessus → `photo_base64` non vide ; import d'un PDF texte seul → `photo_base64 is None` et statut 200.

Run: `cd backend && pytest tests/test_extraction.py tests/test_cv.py -v`
Expected: FAIL (`extract_photo` inexistant / champs absents).

- [ ] **Step 2: Implémenter `extract_photo` dans extraction.py**

```python
PHOTO_MAX_BYTES = 2 * 1024 * 1024
_PHOTO_MIN_EDGE = 100
_PHOTO_MIN_DOCX_BYTES = 5 * 1024
_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def extract_photo(path: Path, extension: str) -> tuple[bytes, str] | None:
    """Best-effort : (octets, ext sans point) de la photo probable, ou None. Ne lève jamais."""
    try:
        if extension == ".pdf":
            return _extract_photo_pdf(path)
        if extension == ".docx":
            return _extract_photo_docx(path)
    except Exception:  # noqa: BLE001 - la photo est optionnelle pour l'import
        return None
    return None


def _extract_photo_pdf(path: Path) -> tuple[bytes, str] | None:
    best: tuple[int, bytes, str] | None = None
    with fitz.open(str(path)) as document:
        for page in document:
            for image in page.get_images(full=True):
                xref, width, height = image[0], image[2], image[3]
                if width < _PHOTO_MIN_EDGE or height < _PHOTO_MIN_EDGE:
                    continue
                area = width * height
                if best is not None and area <= best[0]:
                    continue
                extracted = document.extract_image(xref)
                data = extracted.get("image") or b""
                ext = (extracted.get("ext") or "").lower()
                if not data or f".{ext}" not in _PHOTO_EXTENSIONS or len(data) > PHOTO_MAX_BYTES:
                    continue
                best = (area, data, ext)
    if best is None:
        return None
    return best[1], best[2]


def _extract_photo_docx(path: Path) -> tuple[bytes, str] | None:
    document = docx.Document(str(path))
    best: tuple[int, bytes, str] | None = None
    for part in document.part.package.iter_parts():
        if "/media/" not in str(part.partname) or not str(part.partname).endswith(tuple(_PHOTO_EXTENSIONS)):
            continue
        data = part.blob
        if len(data) < _PHOTO_MIN_DOCX_BYTES or len(data) > PHOTO_MAX_BYTES:
            continue
        if best is None or len(data) > best[0]:
            best = (len(data), data, str(part.partname).rsplit(".", 1)[-1].lower())
    if best is None:
        return None
    return best[1], best[2]
```

Vérifier les API fitz/python-docx réelles utilisées dans le dépôt (versions installées) ; ajuster minimalement si un attribut diffère, tests à l'appui.

- [ ] **Step 3: Schéma + endpoint**

`schemas.py` :

```python
class ImportResult(BaseModel):
    content: ResumeContent
    warnings: list[str]
    photo_base64: str | None = None
    photo_extension: str | None = None
```

`router.py` endpoint import : dans le `TemporaryDirectory`, après `extract_blocks`, ajouter l'extraction photo best-effort, puis attacher au résultat :

```python
import base64  # en tête si absent
...
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / f"import{extension}"
        path.write_bytes(data)
        blocks = extract_blocks(path, extension)
        photo = extract_photo(path, extension)
    result = parse_resume(blocks)
    if photo is not None:
        result.photo_base64 = base64.b64encode(photo[0]).decode("ascii")
        result.photo_extension = photo[1]
    return result
```

Importer `extract_photo` depuis `app.services.extraction` (même ligne d'import que `extract_blocks`).

- [ ] **Step 4: Vérifier**

Run: `cd backend && pytest tests/test_extraction.py tests/test_cv.py tests/test_cv_import.py -v && ruff check app/services/extraction.py app/modules/cv/router.py app/modules/cv/schemas.py`
Expected: tous verts.

- [ ] **Step 5: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Frontend — vignette photo en revue + upload automatique après génération

**Files:**
- Modify: `frontend/lib/cv-api.ts` (`CvImportResult` l. 144-147), `frontend/app/(dashboard)/cv/page.tsx` (état `parsedPhoto`, `startExtraction`, revue, `generateImport`)

**Interfaces:**
- Consumes Task 2 : `photo_base64: string | null`, `photo_extension: string | null` dans la réponse d'import ; `uploadResumePhoto(id, file)` existant (cv-api.ts, POST `/cv/resumes/{id}/photo`).
- Produces: `parsedPhoto: { base64: string; extension: string } | null` ; vignette `alt="Photo détectée"` à l'écran de revue ; upload best-effort après génération réussie (avant le panneau « done »).

- [ ] **Step 1: Types cv-api**

```ts
export type CvImportResult = {
  content: ResumeContent;
  warnings: string[];
  photo_base64: string | null;
  photo_extension: string | null;
};
```

- [ ] **Step 2: État photo dans l'assistant**

Près de `parsedContent` :

```tsx
const [parsedPhoto, setParsedPhoto] = useState<{ base64: string; extension: string } | null>(null);
```

- `startExtraction` : sur succès, `setParsedPhoto(result.photo_base64 && result.photo_extension ? { base64: result.photo_base64, extension: result.photo_extension } : null);`
- `resetImportWizard` : ajouter `setParsedPhoto(null);`

- [ ] **Step 3: Vignette à l'écran de revue**

En tête du bloc review (avant le titre « Vérifiez les informations extraites » ou juste après), quand `parsedPhoto` :

```tsx
{parsedPhoto ? (
  <div className="flex items-center gap-3">
    <img
      src={`data:image/${parsedPhoto.extension === "jpg" ? "jpeg" : parsedPhoto.extension};base64,${parsedPhoto.base64}`}
      alt="Photo détectée"
      className="h-16 w-16 rounded-full object-cover"
    />
    <p className="text-xs text-muted">Photo détectée dans le fichier importé.</p>
  </div>
) : null}
```

- [ ] **Step 4: Upload après génération**

Helper dans le composant (près de `generateImport`) :

```tsx
const uploadParsedPhoto = async (resumeId: string) => {
  if (!parsedPhoto) return;
  try {
    const binary = atob(parsedPhoto.base64);
    const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
    const mime =
      parsedPhoto.extension === "jpg" || parsedPhoto.extension === "jpeg"
        ? "image/jpeg"
        : `image/${parsedPhoto.extension}`;
    const file = new File([bytes], `photo.${parsedPhoto.extension}`, { type: mime });
    const updated = await uploadResumePhoto(resumeId, file);
    setResume(updated);
    setPhotoVersion((value) => value + 1);
  } catch {
    // Photo optionnelle : l'utilisateur pourra l'ajouter manuellement à l'étape Design.
  }
};
```

Appels : branche `replace` après `setResume(updated)` → `await uploadParsedPhoto(updated.id);` ; branche `new` après `selectCreated(created)` → `await uploadParsedPhoto(created.id);` — dans les deux cas **avant** `setImportStep("done")`.

- [ ] **Step 5: Vérifier**

Run: `cd frontend && npm run typecheck && npm run lint`
Expected: aucune erreur. Vérifier qu'il n'y a pas de warning « unused » (ex. `photoVersion` déjà utilisé ailleurs — oui).

- [ ] **Step 6: (Désactivé) Commit** — ne pas exécuter.

---

### Task 4: e2e photo + vérification finale + rebuild Docker complet

**Files:**
- Modify: `frontend/e2e/cv.spec.ts` uniquement (plus correctif minimal éventuel des Tasks 1-3 si un gate échoue, à rapporter)

**Interfaces:**
- Consumes Tasks 1-3 : mock d'import peut renvoyer `photo_base64`/`photo_extension` ; upload photo = `POST **/api/v1/cv/resumes/{id}/photo` ; vignette `alt="Photo détectée"`.

- [ ] **Step 1: Nouveaux tests e2e photo**

Constante en tête du fichier e2e (PNG 1×1 valide) :

```ts
const tinyPngBase64 =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8Xw8AAwMCAO+ip1sAAAAASUVORK5CYII=";
```

Test 1 — photo détectée : mock `/cv/import` → `{ content, warnings: [], photo_base64: tinyPngBase64, photo_extension: "png" }` ; mock upload `**/api/v1/cv/resumes/r1/photo` (POST) qui capture la requête et répond `{ ...resume, has_photo: true }` ; après génération en mode remplacement, asserter : vignette visible à la revue (`getByAltText("Photo détectée")`), requête d'upload reçue, panneau « Votre CV a été généré. » visible.

Test 2 — sans photo : mock d'import sans champ photo (ou `photo_base64: null`) ; génération → panneau final visible et **aucun** appel d'upload photo (compteur de requêtes capturées = 0).

- [ ] **Step 2: Gates complètes**

Run backend : `cd backend && pytest -q && ruff check app`
Run frontend : `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`
Expected : tout vert (backend complet, e2e cv = tests existants + 2 nouveaux photo).

- [ ] **Step 3: Rebuild Docker complet**

Run : `docker compose up -d --build backend frontend` (depuis `/home/laura/WorkAI` ; en cas d'échec réseau au build, relancer la même commande une fois)
puis : `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:59124/cv` et `curl -s http://localhost:59123/health`
Expected : `200` / `200`.

- [ ] **Step 4: Rapport + (Désactivé) Commit**

Écrire le rapport demandé par le contrôleur. Ne pas commiter.
