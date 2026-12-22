# Phase 2 — Parité éditeur cv.fr — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Réordonnancement des entrées, ordre des rubriques libre et masquage au rendu (aperçu + PDF + DOCX identiques), revue d'import enrichie avec aperçu parsé complet.

**Architecture:** `section_order` + `hidden_sections` ajoutés à `ResumeContent` (JSON, défauts `[]`, validation contre l'ensemble canonique). Une règle de résolution unique (TS et Python) : clés connues de `section_order` d'abord, puis ordre canonique `summary, experiences, education, skills, languages, certifications, interests, qualities, custom_sections`, moins les masquées. L'aperçu et les renderers construisent une map clé→rendu par zone (MAIN/SIDE) et itèrent l'ordre résolu filtré par zone. L'éditeur gagne `moveItem` + boutons ↑↓ partout et un panneau « Sections du CV ».

**Tech Stack:** Python 3.12 (pytest, PyMuPDF/python-docx pour assertions d'ordre), Next.js/TypeScript, Playwright, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-editor-parity-design.md`

## Global Constraints

- Rétrocompatibilité : CVs stockés sans les nouveaux champs → ordre canonique, aucun rendu masqué, aucune migration.
- `custom_sections` = un seul bloc ordonnançable dans cette phase.
- L'aperçu single-column s'aligne sur l'ordre canonique d'export (changements visibles assumés, couverts par les tests).
- Fichiers : backend `schemas.py`, `renderers.py`, tests ; frontend `lib/cv-api.ts`, `lib/cv-templates.ts`, `lib/cv-sample.ts`, `components/cv/resume-preview.tsx`, `app/(dashboard)/cv/page.tsx`, `e2e/cv.spec.ts`, `tests/` (unitaires).
- **Ne jamais commiter.**

Constants partagées (noms exacts, identiques des deux côtés) :

```text
SECTION_KEYS = summary, experiences, education, skills, languages, certifications, interests, qualities, custom_sections
DEFAULT_SECTION_ORDER = même liste
MAIN_ZONE = summary, experiences, education, certifications, custom_sections
SIDE_ZONE = skills, languages, interests, qualities
```

---

### Task 1: Backend — champs modèle + renderers ordonnés/masqués

**Files:**
- Modify: `backend/app/modules/cv/schemas.py` (`ResumeContent` ~l.137-149)
- Modify: `backend/app/modules/cv/renderers.py` (`render_pdf`, `render_docx`)
- Test: `backend/tests/test_cv_renderers.py` (nouveau)

**Interfaces:**
- Produces: `ResumeContent.section_order: list[str]`, `hidden_sections: list[str]` (validés contre `SECTION_KEYS`) ; helper `ordered_section_keys(content) -> list[str]` dans renderers.py (ou schemas.py) utilisé par PDF/DOCX. Task 2 (frontend) miroir exactement ces noms.

- [ ] **Step 1: Tests RED (renderers)**

Créer `backend/tests/test_cv_renderers.py` : construire des `ResumeContent` via les schémas existants (reprendre les fixtures de `test_cv.py`), appeler les fonctions de rendu exportées utilisées par `service.export_bytes`, extraire le texte (PyMuPDF pour PDF, python-docx pour DOCX), asserter :

```python
def test_pdf_respects_section_order_and_hidden():
    content = ResumeContent(
        summary="Profil résumé unique.",
        experiences=[Experience(title="Dev", company="Acme", start_date="2020-01")],
        skills=[Skill(name="Python")],
        certifications=[Certification(name="PMP")],
        section_order=["skills", "experiences", "summary"],
        hidden_sections=["certifications"],
    )
    text = extract_pdf_text(render_pdf(content, ...))  # adapter à la signature réelle
    assert text.index("Compétences") < text.index("Expériences") < text.index("Profil")
    assert "PMP" not in text

def test_docx_respects_section_order_and_hidden():
    # même contenu, rendu DOCX, ordre des titres de section dans les paragraphes
    ...

def test_default_order_when_section_order_empty():
    # sans section_order : ordre canonique summary→exp→edu→skills→lang→cert→interests→qualities→custom
    ...

def test_unknown_section_keys_are_dropped_by_validation():
    content = ResumeContent(section_order=["skills", "nimporte-quoi", "skills"], hidden_sections=["inconnu"])
    assert content.section_order == ["skills"]
    assert content.hidden_sections == []
```

Adapter les appels aux signatures réelles de `renderers.py` (lire les fonctions publiques utilisées par `service.export_bytes`).

Run: `cd backend && pytest tests/test_cv_renderers.py -v`
Expected: FAIL (ordre actuel codé en dur, champs absents).

- [ ] **Step 2: Schéma — champs + validateur**

Dans `schemas.py` :

```python
SECTION_KEYS = (
    "summary", "experiences", "education", "skills", "languages",
    "certifications", "interests", "qualities", "custom_sections",
)
DEFAULT_SECTION_ORDER = SECTION_KEYS

def _clean_section_keys(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values or []:
        if value in SECTION_KEYS and value not in seen:
            seen.add(value)
            result.append(value)
    return result

def ordered_section_keys(section_order: list[str], hidden_sections: list[str]) -> list[str]:
    ordered = _clean_section_keys(section_order)
    hidden = set(_clean_section_keys(hidden_sections))
    result = [key for key in ordered if key not in hidden]
    result += [key for key in DEFAULT_SECTION_ORDER if key not in ordered and key not in hidden]
    return result
```

Champs sur `ResumeContent` :

```python
section_order: list[str] = Field(default_factory=list, max_length=16)
hidden_sections: list[str] = Field(default_factory=list, max_length=16)

@field_validator("section_order", "hidden_sections", mode="after")
@classmethod
def _validate_section_keys(cls, value: list[str]) -> list[str]:
    return _clean_section_keys(value)
```

(Importer `field_validator` si absent ; placer `SECTION_KEYS`/`ordered_section_keys` dans schemas.py pour réutilisation renderers.)

- [ ] **Step 3: Renderers — itération ordonnée**

- DOCX (`render_docx`) : transformer les blocs inline en dict `key -> builder()` retournant la liste de paragraphes ; écrire dans l'ordre `ordered_section_keys(content.section_order, content.hidden_sections)`. Les en-têtes de section existants (labels) sont conservés par builder.
- PDF (`render_pdf`) : même extraction en builders de flowables retournant une liste ; story principale = clés MAIN dans l'ordre résolu ; sidebar = photo/coordonnées/profil personnel (inchangés) + clés SIDE via **les mêmes builders** (supprimer la duplication sidebar skills/languages/interests ~l.580-610) ; `qualities` passe en SIDE (parité aperçu — noter que le PDF sidebar actuel la met en colonne principale : changement assumé, couvert par test). Vérifier qu'en template sidebar le summary n'est rendu qu'une fois (conserver le mécanisme actuel d'exclusion/inclusion existant entre story et sidebar tel quel — ne pas changer les zones, seulement l'ordre intra-zone et la source des builders).
- Templates non-sidebar PDF : ordre complet résolu en colonne unique.

- [ ] **Step 4: Vérifier**

Run: `cd backend && pytest tests/test_cv_renderers.py tests/test_cv.py -v && ruff check app`
Expected : tous verts.

- [ ] **Step 5: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: Frontend modèle + aperçu ordonné + boutons de réordonnancement + panneau Rubriques

**Files:**
- Modify: `frontend/lib/cv-api.ts` (`ResumeContent`), `frontend/lib/cv-templates.ts` (clés, `moveItem`, résolution, factories), `frontend/lib/cv-sample.ts`, `frontend/components/cv/resume-preview.tsx` (zones ordonnées), `frontend/app/(dashboard)/cv/page.tsx` (`MoveButtons`, `RepeatItem` props, lignes ad-hoc, panneau « Sections du CV », normalisation `toDraft`)
- Test: `frontend/tests/cv-editor-helpers.test.ts` (nouveau, unitaire), `frontend/e2e/cv.spec.ts` (Step 5)

**Interfaces:**
- Consumes Task 1 : noms de champs `section_order`/`hidden_sections` et clés canoniques identiques.
- Produces: `CvSectionKey`, `DEFAULT_SECTION_ORDER`, `SECTION_ZONES`, `resolveSectionKeys(content)`, `moveItem(list, index, dir)` ; libellés aria FR « Monter … »/« Descendre … » consommés par Task 3 e2e.

- [ ] **Step 1: Tests unitaires RED (helpers)**

Créer `frontend/tests/cv-editor-helpers.test.ts` (même style que `cv-sample.test.ts`) :

```ts
import { describe, expect, it } from "vitest";
import { moveItem, resolveSectionKeys } from "@/lib/cv-templates";

describe("moveItem", () => {
  it("swaps with neighbours and clamps at bounds", () => {
    expect(moveItem(["a", "b", "c"], 1, -1)).toEqual(["b", "a", "c"]);
    expect(moveItem(["a", "b", "c"], 0, -1)).toEqual(["a", "b", "c"]);
    expect(moveItem(["a", "b", "c"], 2, 1)).toEqual(["a", "b", "c"]);
    expect(moveItem(["a", "b", "c"], 0, 1)).toEqual(["b", "a", "c"]);
  });
});

describe("resolveSectionKeys", () => {
  it("defaults to canonical order", () => {
    expect(resolveSectionKeys([], [])).toEqual(DEFAULT_SECTION_ORDER);
  });
  it("applies custom order, then remainder, minus hidden and unknown", () => {
    expect(resolveSectionKeys(["skills", "inconnu", "skills"], ["education"])).toEqual([
      "skills", "summary", "experiences", "languages", "certifications", "interests", "qualities", "custom_sections",
    ]);
  });
});
```

(Aligner l'import de `DEFAULT_SECTION_ORDER` et les valeurs au Step 2 ; ordre canonique = summary, experiences, education, skills, languages, certifications, interests, qualities, custom_sections.)

Run: `cd frontend && npm run test`
Expected: FAIL (helpers absents).

- [ ] **Step 2: Types + helpers dans cv-templates.ts / cv-api.ts**

- `cv-api.ts` : `section_order: CvSectionKey[]; hidden_sections: CvSectionKey[]` sur `ResumeContent` (importer le type depuis cv-templates ou le définir dans cv-api et le réexporter — choisir le moindre couplage cohérent avec les imports existants).
- `cv-templates.ts` : `CV_SECTION_KEYS`, `DEFAULT_SECTION_ORDER`, `SECTION_ZONES` (MAIN/SIDE), `resolveSectionKeys(sectionOrder, hidden)`, `moveItem`, factories `emptyResumeContent()` avec les deux champs `[]`.
- `cv-sample.ts` : champs ajoutés (`section_order: []`, `hidden_sections: []` ou ordre explicite canonique — choisir `[]` + défauts, le sample doit rester valide).

- [ ] **Step 3: Aperçu ordonné (resume-preview.tsx)**

- Construire `sectionNodes: Partial<Record<CvSectionKey, ReactNode>>` à partir des constantes existantes (`profileSec`→`summary`, `expSec`→`experiences`, etc., `customSecs`→`custom_sections`).
- `ordered = resolveSectionKeys(content.section_order, content.hidden_sections)` ; `mainBody = ordered.filter(k => MAIN_ZONE.includes(k)).map(k => sectionNodes[k])`, idem SIDE.
- Familles sidebar/banner/classic inchangées structurellement (seul le contenu des zones change ; single-column = liste ordonnée complète via MAIN+SIDE concaténés **dans l'ordre résolu global** — pour banner/classic, rendre `ordered.map(...)` directement plutôt que mainBody+sideBody concaténés, pour respecter l'ordre inter-zones en colonne unique).

- [ ] **Step 4: Éditeur — MoveButtons + panneau Rubriques + normalisation**

- `moveItem` câblé via `updateContent` partout où il y a add/supprimer d'items (expériences, formation, skills, langues, certifications, intérêts, qualités, sections custom, items custom) : boutons ↑/↓ (icônes `ChevronUp`/`ChevronDown` déjà importées) avec `aria-label` FR (« Monter l'expérience », « Descendre la compétence », … — forme générique par type via dictionnaire local), désactivés aux bornes, à côté des boutons supprimer existants. `RepeatItem` : props optionnelles `onMoveUp/onMoveDown` rendues avant la corbeille.
- Panneau « Sections du CV » en tête de l'étape 3 (avant Expériences) : pour chaque zone (titres « Colonne principale » / « Colonne latérale »), lignes = rubriques de la zone **dans l'ordre résolu actuel**, chacune : label (`cvLabels(language)` — attention clé summary→`profile`), boutons Monter/Descendre (matérialisent `section_order` complet résolu puis swap dans la zone — un swap ne traverse pas les zones), toggle œil (`Eye`/`EyeOff` lucide — vérifier l'import existant, sinon icônes texte) pour `hidden_sections` ; rubrique masquée affichée en atténué.
- `toDraft` : normaliser `section_order`/`hidden_sections` par fusion sur `[]` si absents (payloads anciens/mockés) sans écraser le contenu serveur.

- [ ] **Step 5: E2E réordonnancement + masquage (partie éditeur)**

Ajouter dans `cv.spec.ts` :

```ts
test("reordering entries and sections, hiding a section", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^3\. Expériences$/ }).click();
  // Deux expériences : ajouter via le bouton existant, puis monter la seconde.
  await page.getByRole("button", { name: /ajouter une expérience/i }).click();
  await page.getByRole("button", { name: /descendre l'expérience/i }).first().click();
  // Masquer les langues via le panneau Rubriques, puis vérifier l'absence dans l'aperçu.
  await page.getByRole("button", { name: /masquer langues/i }).click();
  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Français", { exact: true })).toBeHidden();
});
```

Adapter les libellés aria au Step 4 (les fixer exactement ici : `Monter l'expérience`/`Descendre l'expérience`, `Masquer Langues`/`Afficher Langues` — le test doit utiliser les noms réels produits). Mettre à jour le fixture `content` e2e avec les deux nouveaux champs (`section_order: []`, `hidden_sections: []`).

- [ ] **Step 6: Vérifier**

Run: `cd frontend && npm run test && npm run typecheck && npm run lint && npm run test:e2e -- e2e/cv.spec.ts`
Expected : tous verts.

- [ ] **Step 7: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Revue d'import enrichie (aperçu parsé) + e2e

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx` (bloc review de l'assistant d'import), `frontend/e2e/cv.spec.ts`
- Consumes Task 2 : `ResumePreview` (déjà importé dans page.tsx pour la colonne aperçu), réglages de repli de `generateImport`.

- [ ] **Step 1: Aperçu dans la revue**

Sous le résumé des compteurs du bloc review, ajouter (conteneur borné défilant, même pattern que la colonne aperçu éditeur) :

```tsx
<div className="max-h-[420px] overflow-auto rounded-md bg-slate-100 p-3">
  <ResumePreview
    content={parsedContent}
    templateKey={draft?.template_key ?? "classic"}
    accentColor={draft?.accent_color ?? "#2563EB"}
    fontFamily={draft?.font_family ?? "helvetica"}
    font_size={draft?.font_size ?? 10}
    line_spacing={draft?.line_spacing ?? 1.15}
    language={draft?.language ?? "fr"}
    photoUrl={parsedPhoto ? `data:image/${parsedPhoto.extension === "jpg" ? "jpeg" : parsedPhoto.extension};base64,${parsedPhoto.base64}` : null}
    decorative
  />
</div>
```

Vérifier la signature exacte de `ResumePreview` (props vues dans la colonne aperçu) et les noms de champs du draft (`font_size`, `line_spacing`).

- [ ] **Step 2: E2E revue enrichie**

Dans le test « import review asks to replace or create after correcting extracted data » existant, ajouter avant la génération : l'aperçu décoratif contient le nom importé :

```ts
await expect(page.getByText("Amina Benali").first()).toBeVisible();
```

(renforcé : après correction du prénom à « Zoé », l'aperçu reflète « Zoé Benali » — asserter dans le test de correction pré-génération existant.)

- [ ] **Step 3: Vérifier**

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts && npm run typecheck && npm run lint`
Expected : tous verts.

- [ ] **Step 4: (Désactivé) Commit** — ne pas exécuter.

---

### Task 4: Vérification finale + rebuild complet + smokes

**Files:** aucun sauf correctif minimal signalé.

- [ ] **Step 1: Gates complètes** — backend `pytest && ruff check app` ; frontend `typecheck && lint && test && test:e2e -- e2e/cv.spec.ts`. Comptages exacts rapportés.
- [ ] **Step 2: Rebuild** — `docker compose up -d --build backend worker beat frontend` (retry unique si échec réseau build).
- [ ] **Step 3: Smokes conteneur** — (a) rendu PDF avec `section_order` personnalisé + section masquée : ordre des titres dans le texte extrait, section absente ; (b) DOCX idem ; (c) HTTP `/cv` 200, `/health` 200.
- [ ] **Step 4: Rapport + (Désactivé) Commit.**
