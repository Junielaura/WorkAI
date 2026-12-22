# Modèles CV cv.fr Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remplacer les 3 modèles actuels par 12 modèles inspirés de cv.fr, rendus à l'identique en aperçu, PDF et DOCX.

**Architecture:** Un catalogue backend `TEMPLATES` décrit les 12 modèles et 4 familles (`classic`, `sidebar`, `banner`, `timeline`). Les renderers PDF/DOCX dispatchent par famille depuis un paquet `renderers/`. Le frontend décline les mêmes 4 familles en composants d'aperçu et utilise les mêmes métadonnées.

**Tech Stack:** FastAPI, Pydantic v2, SQLAlchemy, Alembic, ReportLab, python-docx, Pillow, Next.js 14, React, Tailwind, Playwright, Vitest.

## Global Constraints

- Aucun asset ou visuel cv.fr copié ; les mises en page sont des implémentations maison.
- Les 12 clés : `classic`, `professional`, `simple`, `elegant`, `luxe`, `vertical`, `circular`, `metro`, `horizontal`, `modern`, `informel`, `chrono`.
- `minimal` est migré vers `simple`.
- L'aperçu, le PDF et le DOCX utilisent la même clé de modèle et le même contenu.
- Le CV importé reprend le modèle, la couleur, la police, la taille, l'interligne et la langue du CV courant ; sinon Classique.
- Le DOCX des modèles riches est rendu avec des tableaux.
- Pas de commentaires de code ajoutés.

---

### Task 1: Catalogue et schémas backend

**Files:**
- Modify: `backend/app/modules/cv/schemas.py`
- Modify: `backend/app/modules/cv/router.py`
- Create: `backend/alembic/versions/0014_cv_templates.py`
- Test: `backend/tests/test_cv.py`

**Interfaces:**
- Produces: `TemplateKey` (12 valeurs), `CvTemplateFamily` (`classic|sidebar|banner|timeline`), `TemplateOut.family`, `TemplateOut.default_font`, `TemplateOut.circular_photo`.
- Produces: `renderers.TEMPLATES` avec les clés, familles, accents, polices, photo.

- [ ] **Step 1: Écrire le test des 12 modèles**

```python
def test_templates_are_exposed(client, register) -> None:
    headers = _auth(client, register, "templates@example.com")
    response = client.get("/api/v1/cv/templates", headers=headers)
    assert response.status_code == 200
    items = {item["key"]: item for item in response.json()}
    assert set(items) == {
        "classic", "professional", "simple", "elegant", "luxe", "vertical",
        "circular", "metro", "horizontal", "modern", "informel", "chrono",
    }
    assert {item["family"] for item in items.values()} == {
        "classic", "sidebar", "banner", "timeline",
    }
    assert items["circular"]["circular_photo"] is True
    assert items["chrono"]["default_font"] == "calibri"
```

- [ ] **Step 2: Vérifier l'échec**

Run: `cd /home/laura/WorkAI/backend && .venv/bin/pytest -q tests/test_cv.py::test_templates_are_exposed`
Expected: FAIL, seulement 3 clés.

- [ ] **Step 3: Étendre les schémas**

```python
TemplateKey = Literal[
    "classic", "professional", "simple", "elegant", "luxe", "vertical",
    "circular", "metro", "horizontal", "modern", "informel", "chrono",
]
CvTemplateFamily = Literal["classic", "sidebar", "banner", "timeline"]

class TemplateOut(BaseModel):
    key: str
    name: str
    description: str
    family: CvTemplateFamily
    default_accent: str
    default_font: FontFamily
    supports_photo: bool
    circular_photo: bool
```

- [ ] **Step 4: Construire le catalogue**

Dans `renderers.py`, remplacer `TEMPLATES` par les 12 entrées du spec avec `family`, `default_accent`, `default_font`, `supports_photo`, `circular_photo`. Adapter `router.py` :

```python
for key, meta in renderers.TEMPLATES.items():
    TemplateOut(
        key=key,
        name=str(meta["name"]),
        description=str(meta["description"]),
        family=meta["family"],
        default_accent=str(meta["default_accent"]),
        default_font=meta["default_font"],
        supports_photo=bool(meta["supports_photo"]),
        circular_photo=bool(meta["circular_photo"]),
    )
```

- [ ] **Step 5: Migration de compatibilité**

```python
revision = "0014_cv_templates"
down_revision = "0013_cv_typography"

def upgrade() -> None:
    op.execute("UPDATE resumes SET template_key = 'simple' WHERE template_key = 'minimal'")

def downgrade() -> None:
    op.execute("UPDATE resumes SET template_key = 'minimal' WHERE template_key = 'simple'")
```

- [ ] **Step 6: Tester puis nettoyer**

Run: `cd /home/laura/WorkAI/backend && .venv/bin/pytest -q tests/test_cv.py::test_templates_are_exposed && .venv/bin/ruff check app tests`
Expected: PASS + All checks passed.

---

### Task 2: Paquet de rendu PDF

**Files:**
- Create: `backend/app/modules/cv/renderers/__init__.py`
- Create: `backend/app/modules/cv/renderers/common.py`
- Create: `backend/app/modules/cv/renderers/pdf.py`
- Delete: `backend/app/modules/cv/renderers.py`
- Test: `backend/tests/test_cv.py`

**Interfaces:**
- Consumes: `TEMPLATES`, `TemplateFamily`, `ResumeContent`.
- Produces: `render_pdf(content, *, template_key, accent_color, font_family, font_size=10, line_spacing=1.15, language="fr", photo_path=None) -> bytes`.
- Produces: `_pdf_classic`, `_pdf_sidebar`, `_pdf_banner`, `_pdf_timeline`.

- [ ] **Step 1: Ajouter un test de contenu par famille**

```python
@pytest.mark.parametrize("template_key", ["classic", "professional", "simple", "elegant", "luxe", "vertical", "circular", "metro", "horizontal", "modern", "informel", "chrono"])
def test_each_template_exports_pdf_with_sections(client, register, template_key) -> None:
    headers = _auth(client, register, f"{template_key}@example.com")
    resume = _create_resume(client, headers)
    content = {"basics": {"first_name": "Jean", "last_name": "Dupont", "email": "jean@example.com"}, "summary": "Profil test.", "experiences": [{"title": "Analyste", "company": "Acme"}], "skills": [{"name": "SQL", "level": 4}], "languages": [{"name": "Français", "level": "C1"}]}
    client.patch(f"/api/v1/cv/resumes/{resume['id']}", json={"template_key": template_key, "content": content}, headers=headers)
    pdf = client.get(f"/api/v1/cv/resumes/{resume['id']}/export?format=pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    assert len(pdf.content) > 1500
```

- [ ] **Step 2: Créer `common.py`**

Y déplacer les helpers existants : `_labels`, `_fmt_date`, `_period`, `_full_name`, `_contact_items`, `_personal_items`, `_supports_photo`, styles PDF, `_p`, `_pdf_heading`, builders de sections. Ajouter :

```python
def circular_photo_bytes(photo_path: Path) -> io.BytesIO | None:
    from PIL import Image, ImageDraw, ImageOps

    try:
        image = ImageOps.exif_transpose(Image.open(photo_path)).convert("RGBA")
    except Exception:
        return None
    size = min(image.size)
    image = ImageOps.fit(image, (size, size))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size, size), fill=255)
    image.putalpha(mask)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer
```

- [ ] **Step 3: Créer `pdf.py` avec dispatch**

```python
def render_pdf(content, *, template_key, accent_color, font_family, font_size=10, line_spacing=1.15, language="fr", photo_path=None):
    spec = TEMPLATES.get(template_key, TEMPLATES["classic"])
    style = _pdf_styles(colors.HexColor(accent_color), *PDF_FONTS.get(font_family, PDF_FONTS["helvetica"]), font_size, line_spacing)
    family = spec["family"]
    if family == "sidebar":
        return _pdf_sidebar(content, spec, style, accent_color, font_size, line_spacing, language, photo_path)
    if family == "banner":
        return _pdf_banner(content, spec, style, accent_color, font_size, line_spacing, language, photo_path)
    if family == "timeline":
        return _pdf_timeline(content, spec, style, accent_color, font_size, line_spacing, language, photo_path)
    return _pdf_classic(content, spec, style, accent_color, font_size, line_spacing, language, photo_path)
```

- [ ] **Step 4: Implémenter les 4 familles PDF**

- `classic` : `SimpleDocTemplate` avec variantes `boxed`, `centered`, `dark`, `minimal`, `luxe` selon `spec["style"]`.
- `sidebar` : `BaseDocTemplate`, `PageTemplate` avec frames gauche/droite, `NextPageTemplate("later")`, `KeepInFrame` pour la barre, `FrameBreak`, fond de barre dessiné en `onPage`.
- `banner` : en-tête `Table` pleine largeur avec fond accent ou teinté, texte blanc ou foncé, photo à droite.
- `timeline` : en-têtes standards, expériences/formation en tableaux `[date, "●", contenu]` avec `LINEBEFORE` accent.

- [ ] **Step 5: Rendre l'ancienne API inchangée**

`renderers/__init__.py` :

```python
from app.modules.cv.renderers.common import TEMPLATES, PDF_FONTS, DOCX_FONTS
from app.modules.cv.renderers.pdf import render_pdf
from app.modules.cv.renderers.docx import render_docx

__all__ = ["TEMPLATES", "PDF_FONTS", "DOCX_FONTS", "render_pdf", "render_docx"]
```

- [ ] **Step 6: Tester**

Run: `cd /home/laura/WorkAI/backend && .venv/bin/pytest -q tests/test_cv.py -k "pdf or template" && .venv/bin/ruff check app`
Expected: PASS.

---

### Task 3: Rendu DOCX multi-familles

**Files:**
- Create: `backend/app/modules/cv/renderers/docx.py`
- Modify: `backend/requirements.txt`
- Test: `backend/tests/test_cv.py`

**Interfaces:**
- Produces: `render_docx(...)` même signature que l'existant.
- Produces: `_docx_classic`, `_docx_sidebar`, `_docx_banner`, `_docx_timeline`.

- [ ] **Step 1: Test DOCX par modèle**

```python
@pytest.mark.parametrize("template_key", ["classic", "vertical", "horizontal", "chrono"])
def test_docx_templates_keep_content(client, register, template_key) -> None:
    headers = _auth(client, register, f"docx-{template_key}@example.com")
    resume = _create_resume(client, headers)
    content = {"basics": {"first_name": "Jean", "last_name": "Dupont", "email": "jean@example.com"}, "summary": "Profil test.", "experiences": [{"title": "Analyste", "company": "Acme"}], "education": [{"degree": "Master", "school": "Université"}]}
    client.patch(f"/api/v1/cv/resumes/{resume['id']}", json={"template_key": template_key, "content": content}, headers=headers)
    docx = client.get(f"/api/v1/cv/resumes/{resume['id']}/export?format=docx", headers=headers)
    assert docx.status_code == 200 and docx.content[:2] == b"PK"
    document = Document(io.BytesIO(docx.content))
    text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    text += "\n".join(cell.text for table in document.tables for row in table.rows for cell in row.cells)
    for needle in ("Jean Dupont", "Profil test.", "Analyste", "Master"):
        assert needle in text
```

- [ ] **Step 2: Ajouter Pillow**

`requirements.txt` : ajouter `Pillow==13.0.0`.

- [ ] **Step 3: Implémenter `docx.py`**

- Helper de shading de cellule via `OxmlElement("w:shd")`.
- Photo circulaire via `circular_photo_bytes` puis `add_picture(buffer)`.
- `classic` : en-tête et sections, bordure basse des titres via XML.
- `sidebar` : tableau 1×2, fond accent ou teinté, photo, contact/compétences/langues à gauche, contenu principal à droite.
- `banner` : tableau d'en-tête 1×2 avec fond, nom/contacts blancs, photo, contenu dessous.
- `timeline` : tableaux `[date, ●, contenu]` pour expériences et formation.

- [ ] **Step 4: Tester**

Run: `cd /home/laura/WorkAI/backend && .venv/bin/pytest -q tests/test_cv.py -k docx && .venv/bin/ruff check app`
Expected: PASS.

---

### Task 4: Types et métadonnées frontend

**Files:**
- Modify: `frontend/lib/cv-api.ts`
- Modify: `frontend/lib/cv-templates.ts`
- Test: `frontend/e2e/cv.spec.ts`

**Interfaces:**
- Produces: `CvTemplateFamily`, `CvTemplate.family`, `CvTemplate.default_font`, `CvTemplate.circular_photo`.
- Produces: `CV_FAMILIES`, `templateMeta(key)` avec les 12 modèles.

- [ ] **Step 1: Étendre les types**

```ts
export type CvTemplateKey = "classic" | "professional" | "simple" | "elegant" | "luxe" | "vertical" | "circular" | "metro" | "horizontal" | "modern" | "informel" | "chrono";
export type CvTemplateFamily = "classic" | "sidebar" | "banner" | "timeline";
export type CvTemplate = {
  key: CvTemplateKey;
  name: string;
  description: string;
  family: CvTemplateFamily;
  default_accent: string;
  default_font: CvFont;
  supports_photo: boolean;
  circular_photo: boolean;
};
```

- [ ] **Step 2: Remplacer `CV_TEMPLATES`**

Créer les 12 entrées du spec avec les mêmes accents/polices. Ajouter :

```ts
export const CV_FAMILIES: { key: CvTemplateFamily; label: string }[] = [
  { key: "classic", label: "Classiques" },
  { key: "sidebar", label: "Colonnes latérales" },
  { key: "banner", label: "Bandeaux" },
  { key: "timeline", label: "Chronologies" },
];
```

- [ ] **Step 3: Vérifier le typecheck**

Run: `cd /home/laura/WorkAI/frontend && npm run typecheck`
Expected: PASS après adaptation des mocks e2e (`family`, `default_font`, `circular_photo`).

---

### Task 5: Aperçu 4 familles

**Files:**
- Create: `frontend/components/cv/preview-shared.tsx`
- Create: `frontend/components/cv/preview-classic.tsx`
- Create: `frontend/components/cv/preview-sidebar.tsx`
- Create: `frontend/components/cv/preview-banner.tsx`
- Create: `frontend/components/cv/preview-timeline.tsx`
- Modify: `frontend/components/cv/resume-preview.tsx`

**Interfaces:**
- Consumes: `ResumeContent`, `CvTemplateKey`, `CvTemplateFamily`, `font_size`, `line_spacing`, `language`, `photoUrl`.
- Produces: `ResumePreview` dispatch par `templateMeta(templateKey).family`.

- [ ] **Step 1: Extraire les helpers partagés**

`preview-shared.tsx` exporte `PreviewSection`, `ExperienceList`, `EducationList`, `SkillsList`, `LanguagesList`, `CertificationsList`, `InterestsList`, `CustomSections`, `PreviewHeader`, et les types de props.

- [ ] **Step 2: Implémenter les 4 aperçus**

- `ClassicPreview` : variantes `boxed`, `centered`, `dark`, `minimal`, `luxe` via un token `visual`.
- `SidebarPreview` : grille `grid-cols-[32%_1fr]`; fond accent ou teinté ; photo carrée ou circulaire ; contact/compétences/langues à gauche.
- `BannerPreview` : en-tête pleine largeur coloré, photo à droite ; contenu dessous.
- `TimelinePreview` : dates en gouttière, ligne verticale et points accent.

- [ ] **Step 3: Dispatcher**

```tsx
const family = templateMeta(templateKey).family;
if (family === "sidebar") return <SidebarPreview {...props} />;
if (family === "banner") return <BannerPreview {...props} />;
if (family === "timeline") return <TimelinePreview {...props} />;
return <ClassicPreview {...props} />;
```

- [ ] **Step 4: Vérifier**

Run: `cd /home/laura/WorkAI/frontend && npm run typecheck && npm run lint`
Expected: PASS.

---

### Task 6: Sélecteur, import et tests frontend

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx`
- Modify: `frontend/e2e/cv.spec.ts`
- Test: `frontend/e2e/cv.spec.ts`

**Interfaces:**
- Consumes: `CV_FAMILIES`, `templateMeta`.
- Produces: 12 cartes groupées, import avec `draft` courant.

- [ ] **Step 1: Test Playwright de sélection**

```ts
test("the 12 cv.fr templates are selectable", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.goto("/cv");
  for (const label of ["Circulaire", "Vertical", "Chrono", "Horizontal", "Informel"]) {
    await expect(page.getByRole("button", { name: new RegExp(label, "i") }).first()).toBeVisible();
  }
  await page.getByRole("button", { name: /^Vertical/ }).click();
  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Compétences", { exact: true })).toBeVisible();
});
```

- [ ] **Step 2: Grouper le sélecteur**

Itérer `CV_FAMILIES`, puis les modèles dont `family` correspond ; afficher une vignette schématique CSS différente par famille.

- [ ] **Step 3: Import avec modèle courant**

Remplacer les valeurs fixes de `handleImportFile` :

```ts
const created = await cvApi.create({
  title: suggestResumeTitle(result.content),
  template_key: draft?.template_key ?? "classic",
  accent_color: draft?.accent_color ?? "#2563EB",
  font_family: draft?.font_family ?? "helvetica",
  font_size: draft?.font_size ?? 10,
  line_spacing: draft?.line_spacing ?? 1.15,
  language: draft?.language ?? "fr",
  content: result.content,
});
```

- [ ] **Step 4: Tester**

Run: `cd /home/laura/WorkAI/frontend && npx playwright test e2e/cv.spec.ts --reporter=line`
Expected: PASS.

---

### Task 7: Vérification complète et documentation

**Files:**
- Modify: `README.md`
- Modify: `docs/USER_GUIDE.md`
- Modify: `docs/LIMITATIONS.md`
- Modify: `docs/API.md`

- [ ] **Step 1: Documentation**

Mettre à jour : 12 modèles, 4 familles, import avec modèle courant, DOCX via tableaux, migration `minimal` → `simple`.

- [ ] **Step 2: Vérification backend**

Run: `cd /home/laura/WorkAI/backend && .venv/bin/ruff check app tests && .venv/bin/mypy app && .venv/bin/pytest -q`
Expected: PASS.

- [ ] **Step 3: Vérification frontend**

Run: `cd /home/laura/WorkAI/frontend && npm run typecheck && npm run lint && npm test && npx playwright test --reporter=line`
Expected: PASS.

- [ ] **Step 4: Docker et smoke**

Run: `cd /home/laura/WorkAI && docker compose up -d --build backend worker beat frontend`

Puis vérifier : `/health`, migration `0014_cv_templates`, export PDF/DOCX des 12 modèles, import DOCX avec conservation du modèle courant.
