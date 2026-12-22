# Design — Phase 2 : parité éditeur cv.fr (réordonnancement, ordre des rubriques, revue enrichie)

Date : 2026-12-15
Statut : approuvé dans le programme complet P1→P2→P3 (2026-12-15), en attente de relecture du spec.
Périmètre : backend (`schemas.py`, `renderers.py`) + frontend (`cv-api.ts`, `cv-templates.ts`, `cv-sample.ts`, `resume-preview.tsx`, `cv/page.tsx`) + tests. Aucun commit sans confirmation explicite.
Base : audit `explore` du 2026-12-15 (structure éditeur/aperçu/renderers/modèle).

## 1. Contexte (constats de l'exploration)

- Aucun helper de réordonnancement n'existe ; les listes sont éditées par `splice`/`push` sur index, autosave inchangée si on passe par `updateContent`.
- Le contenu est un blob JSON (`models.py:36`, pas de migration pour de nouveaux champs avec défauts) ; `ResumeContent` a `extra="ignore"` et des défauts partout — ajouter `section_order`/`hidden_sections` est rétrocompatible.
- L'ordre des sections est codé en dur à trois endroits **incohérents entre eux** : aperçu single-column (profile→exp→edu→cert→custom→skills→lang→interests→qualities), PDF et DOCX backend (summary→exp→edu→skills→lang→cert→interests→qualities→custom). Le PDF sidebar place `qualities` en colonne principale, l'aperçu en sidebar.
- La revue d'import n'affiche que des compteurs pour les rubriques non-identité ; `ResumePreview` accepte déjà `decorative` + contenu arbitraire — l'aperçu parsé est faisable sans backend nouveau.

## 2. Modèle : `section_order` + `hidden_sections`

Backend `ResumeContent` (schemas.py) et miroir frontend (`cv-api.ts`, `cv-templates.ts`) :

- Clés canoniques (vocabulaire aligné sur `CV_LABELS` existant) : `summary`, `experiences`, `education`, `skills`, `languages`, `certifications`, `interests`, `qualities`, `custom_sections`.
- `section_order: list[str] = []`, `hidden_sections: list[str] = []` (max ~16 entrées).
- Validateur backend : déduplique et **rejette les clés inconnues** (normalise contre l'ensemble canonique, malgré `extra="ignore"`).
- Frontend : union `CvSectionKey`, `DEFAULT_SECTION_ORDER` = ordre canonique d'export (`summary, experiences, education, skills, languages, certifications, interests, qualities, custom_sections`), factories mises à jour (`emptyResumeContent`, `SAMPLE_RESUME_CONTENT`), normalisation défensive dans `toDraft` (fusion des deux champs sur les défauts pour payloads anciens/mockés).
- **Règle de résolution unique** (identique TS et Python) :

```
ordered = [k for k in section_order if k in KEYS and k not in hidden]
        + [k for k in DEFAULT_SECTION_ORDER if k not in section_order and k not in hidden]
```

`custom_sections` reste **un seul bloc** dans cette phase (l'imbrication par section custom exigerait des IDs stables — différé).

## 3. Rendu : ordre libre + masquage, parité preview/PDF/DOCX

Zones (inchangées par famille) : MAIN = {summary, experiences, education, certifications, custom_sections}, SIDE = {skills, languages, interests, qualities}.

- **Aperçu** (`resume-preview.tsx`) : les constantes de sections existantes (null si vide) deviennent une `Record<CvSectionKey, ReactNode>` ; rendu = `ordered ∩ zone` dans chaque zone ; templates single-column rendent la liste ordonnée complète. Sidebar : l'ordre s'applique **dans chaque zone** (un déplacement cross-zone est sans effet visuel sur les templates sidebar — le panneau d'édition regroupe par zone pour le communiquer).
- **PDF** (`renderers.py`) : extraire les blocs inline (summary→custom) en fonctions par section (généraliser le pattern `_pdf_experiences`) ; story principale = `ordered(MAIN)`, sidebar = photo/coordonnées/profil personnel (inchangés) + `ordered(SIDE)` via les **mêmes** fonctions (supprime la duplication sidebar 580–610 et déplace `qualities` en sidebar PDF pour parité aperçu).
- **DOCX** : itérer `ordered(ALL)` (pas de zones, comportement actuel sinon).
- **Ordre par défaut unifié** = ordre d'export actuel ci-dessus : l'aperçu single-column change donc pour se caler dessus (certifications repassent après les langues, sections custom en dernier) — changement visible assumé et testé.
- Sections masquées : exclues partout (aperçu, PDF, DOCX) mais données conservées et éditables dans l'éditeur.

## 4. Éditeur : réordonnancement des entrées + panneau Rubriques

- Helper pur `moveItem(list, index, dir)` dans `cv-templates.ts` (swap adjacent, bornes clampées), testable unitairement.
- Composant `MoveButtons` (haut/bas, `aria-label` français « Monter … » / « Descendre … », désactivés aux bornes) :
  - `RepeatItem` (expériences, formation) : props optionnelles `onMoveUp/onMoveDown` à côté de la corbeille ;
  - lignes ad-hoc (skills, langues, intérêts, qualités, certifications) et sections custom + leurs items : même paire de boutons près des boutons supprimer existants.
  - Toutes les mutations passent par `updateContent` → autosave existant. (Listes index-keyed : perte de focus possible au swap — acceptée, notée.)
- Nouveau panneau **« Sections du CV »** en tête de l'étape 3 : liste des 9 rubriques (labels `CV_LABELS`), regroupées MAIN puis SIDE avec mention de la zone, chacune avec Monter/Descendre (déplace dans `section_order` matérialisé complet au premier changement) et un toggle œil (`hidden_sections`). Le profil (summary) est gérable ici bien que son panneau d'édition soit à l'étape 2.

## 5. Revue d'import enrichie

Dans l'écran de revue de l'assistant d'import (page.tsx), sous le résumé des compteurs :

- Aperçu complet du contenu parsé via `ResumePreview` existant : `content={parsedContent}`, `decorative`, réglages = ceux que `generateImport` appliquerait (draft ouvert, sinon défauts classic/#2563EB/helvetica/10/1.15/fr), `photoUrl` = vignette photo détectée existante (data URI).
- Conteneur à hauteur bornée défilante (même pattern que l'aperçu éditeur).
- Aucun changement aux champs éditables existants ni aux boutons ; l'aperçu se met à jour en direct quand l'utilisateur corrige l'identité/l'accroche (état `parsedContent`).

## 6. Tests

- **Unitaires frontend** (`frontend/tests/`) : `moveItem` (bornes, swap), résolution d'ordre (défaut, partiel, inconnu filtré, masqués exclus) dans `cv-templates.ts`.
- **Backend** (nouveau `backend/tests/test_cv_renderers.py` ou ajouts à `test_cv.py`) : PDF et DOCX rendus depuis un contenu avec ordre personnalisé + section masquée → ordre des titres dans le texte extrait (PyMuPDF/python-docx), section masquée absente ; template sidebar : qualités et skills en sidebar (ordre relatif), pas de duplication.
- **E2E** : monter une expérience → ordre PATCH/aperçu ; masquer une rubrique → absente de l'aperçu, toujours éditable ; réordonner les rubriques → ordre aperçu correspondant ; revue d'import : l'aperçu parsé est visible avant (« Votre CV a été généré » inchangé après) avec le nom importé présent dans l'article d'aperçu décoratif (sélecter par texte, l'aperçu étant `aria-hidden`).
- Suites complètes vertes + rebuild backend+frontend, smokes HTTP.

## 7. Critères d'acceptation

1. Chaque entrée de liste répétable peut être montée/descendue ; l'ordre persisté se reflète dans l'aperçu, le PDF et le DOCX.
2. L'ordre des rubriques et leur masquage sont configurables dans l'éditeur, persistés, et appliqués identiquement par l'aperçu, le PDF et le DOCX (sidebar : intra-zone).
3. L'ordre par défaut est l'ordre d'export actuel, partout (l'aperçu single-column s'y aligne).
4. À la revue d'import, l'utilisateur voit le CV parsé complet avant de générer, en plus des champs identité éditables et de la vignette photo.
5. Anciens CVs (sans les nouveaux champs) : rendu inchangé par rapport à l'ordre canonique, aucune migration requise.
6. Toutes les suites passent ; rebuild complet ; `/cv` et `/health` en 200.

## 8. Limites connues

- Pas d'interleaving des sections custom individuelles avec les rubriques fixes (bloc unique `custom_sections`).
- Templates sidebar : les déplacements cross-zone sont sans effet visuel (regroupement par zone dans le panneau pour le rendre explicite).
- Pas de glisser-déposer souris (boutons haut/bas uniquement) ; focus possible perdu au swap (listes index-keyed).
- DOCX backend sans zones : l'ordre y est la liste complète, sans équivalent sidebar.
