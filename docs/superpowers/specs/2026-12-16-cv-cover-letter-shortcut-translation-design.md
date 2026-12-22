# Design — Raccourci lettre de motivation depuis le CV + traduction FR/EN du CV

Date : 2026-12-16
Statut : approuvé en brainstorming le 2026-12-16, en attente de relecture du spec.
Périmètre : frontend (page CV : raccourci lettre, action de traduction, modale d'aperçu) + backend (endpoint de traduction structurée dans le module CV, extension JSON du provider LLM). Réutilise le module lettre et l'endpoint IA existants. Aucun commit sans confirmation explicite.
Base : exploration du module `backend/app/modules/cv` et de `frontend/app/(dashboard)/cv` + `cover-letters` le 2026-12-16 ; spec précédente `docs/superpowers/specs/2026-12-15-cv-extras-design.md`.

## 1. Contexte (constats vérifiés)

- **Lettre de motivation déjà implémentée** : modèle `CoverLetter`, service user-scoped, router `/cv/cover-letters` (CRUD, duplicate, export PDF/DOCX), page `/cover-letters` (liste, éditeur autosave, modale d'aperçu IA). Génération via `POST /cv/ai/suggest` `kind="cover_letter"` : le service charge le CV lié (`resume_id`) et compose le prompt avec le poste/entreprise du contexte client (`ai_service.py:47-51`, `:99-102`). `docs/LIMITATIONS.md:65` (« pas de lettre de motivation ») est donc obsolète.
- **Aucune entrée depuis la page CV** : `frontend/app/(dashboard)/cv/page.tsx` ne crée ni ne lie de lettre ; la page `/cover-letters` est autonome (`lib/nav.ts`). La lettre est créée avec `resume_id: null` par défaut (`cover-letters/page.tsx:217`).
- **Traduction inexistante** : aucun `translate`/`traduction` dans `backend/app` ni `frontend/{app,lib,components}` (hors classes CSS `-translate-*`). Le champ `Resume.language` (`"fr"|"en"`) ne pilote que les libellés de sections (`cvLabels`) et le rendu ; il **ne traduit pas** le contenu.
- **Provider LLM** : `backend/app/ai/llm.py` — `LLMProvider.chat(messages, *, context=None, max_tokens=None)`. `OllamaChatProvider` poste sur `/api/chat` ; `ExtractiveChatProvider` ne génère pas (abstention) et doit être traité comme indisponible. `ServiceUnavailableError` (503, `ai_unavailable`) existe (`core/errors.py:50`). `record_usage(...)` est réutilisé pour le metering.
- **Contenu CV** : `ResumeContent` (`cv/schemas.py`) — `basics`, `summary`, `experiences[]` (`title`, `company`, `description`, `achievements[]`), `education[]` (`degree`, `school`, `description`), `skills[]`, `languages[]`, `certifications[]`, `interests[]`, `qualities[]`, `custom_sections[]`, `section_order`, `hidden_sections`.

## 2. Raccourci « Lettre de motivation » depuis le CV

**Objectif** : créer en un clic une lettre liée au CV courant et au poste visé, puis ouvrir l'éditeur existant. Aucun changement backend.

**Frontend uniquement**

- Bouton « Lettre de motivation » (icône `Mail`) dans la barre d'actions de l'éditeur CV, à côté des exports PDF/DOCX.
- Clic → modale (pattern modale existant) avec champs :
  - `job_title` — « Poste visé » (requis, sinon bouton désactivé) ;
  - `recipient_company` — « Entreprise » ;
  - `recipient_name` — « Destinataire » ;
  - `city` — « Ville » préremplie depuis `resume.content.basics.city`.
- Confirmer → `coverLettersApi.create({ title: "Lettre de motivation – {job_title}", job_title, recipient_company, recipient_name, city, resume_id })` puis navigation vers `/cover-letters?letter={id}`.
- `/cover-letters` lit `?letter=` via `useSearchParams` ; le composant de page est enveloppé dans `<Suspense>` (exigence Next 14) pour lire le paramètre, puis ouvre cette lettre ; sinon comportement actuel (première de la liste). Un id inconnu/étranger retombe sur le comportement par défaut sans erreur bloquante.
- Le **corps** de la lettre reste produit par le bouton existant « Générer avec l'IA » de l'éditeur (cohérent CV + poste), avec aperçu Utiliser/Ignorer. Aucune auto-application pendant le raccourci.
- Échec de création → message d'erreur inline existant ; la modale reste ouverte.

**Contrat** : réutilise `POST /api/v1/cv/cover-letters` (`CoverLetterCreate`) et la route `/cover-letters`.

## 3. Traduction du CV (FR ⇄ EN, structure préservée)

### 3.1 Backend

**Contrat**

```text
POST /api/v1/cv/resumes/{resume_id}/translate
  Request:  { "target_language": "fr" | "en" }
  Response: { "content": ResumeContent, "provider": str, "model": str }   (non persisté)
  Errors: 404 CV introuvable/étranger ; 400 déjà dans cette langue ;
          503 { code: "ai_unavailable", message: "Le service d'IA est momentanément indisponible." }
```

**Schémas** (`cv/schemas.py`) : `TranslateRequest { target_language: CvLanguage }`, `TranslateResponse { content: ResumeContent, provider: str, model: str }`.

**Service** (`cv/ai_service.py`) : `translate(db, user, resume_id, target_language) -> TranslateResponse`

1. Charger le CV scopé via `cv_service.get_resume` (404 si absent/autre user).
2. Si `resume.language == target_language` → `AppError("Ce CV est déjà dans cette langue.")` (400).
3. Construire une **vue traduisible** (miroir JSON ne contenant que les champs de §3.3), en bornant les tailles (réutiliser les limites `_FIELD_LIMIT`/`_LIST_LIMIT`).
4. Prompt système : traducteur professionnel ; traduire uniquement le texte fourni, vers la langue cible ; conserver faits, noms propres, entreprises, écoles, lieux, dates, URLs, compétences, langues, certifications ; ne rien inventer ni ajouter ; **répondre uniquement par un objet JSON de même forme**.
5. `get_llm_provider().chat([...], json_mode=True, max_tokens=4000)`.
6. Parser le JSON de façon tolérante (objet direct, sinon extraction du premier bloc `{…}`). Fusionner dans une copie profonde de `ResumeContent` : pour chaque champ traduisible, remplacer si la valeur reçue est une chaîne non vide, sinon **conserver l'original** (repli par champ).
7. `provider == "extractive"`, complétion vide, JSON invalide ou provider en exception → `ServiceUnavailableError` (503).
8. Metering `record_usage(operation="cv.translate")` quand l'utilisateur a une organisation (comme `cv.suggest.*`).
9. Retourner `TranslateResponse(content=..., provider=..., model=...)`.

**Extension provider** (`ai/llm.py`) : ajouter `json_mode: bool = False` au Protocol et à `OllamaChatProvider` (ajoute `"format": "json"` au payload quand vrai) ; `ExtractiveChatProvider` ignore le paramètre. Rétrocompatible (défaut `False`).

**Router** (`cv/router.py`) : `POST /resumes/{resume_id}/translate` → `TranslateResponse`. Pas d'entrée d'audit (aucun objet persisté) : le metering `record_usage` suffit.

### 3.2 Frontend

- `cv-api.ts` : type `TranslateResult { content: ResumeContent; provider: string; model: string }` et `cvApi.translate(id, target: CvLanguage)`.
- Page CV, barre d'actions : bouton « Traduire » ouvrant un petit choix de langue cible (défaut = langue opposée à `draft.language` ; désactivé si brouillon non enregistré ou en cours).
- Appel → **modale d'aperçu** : résumé traduit (`summary`) + compteurs par section (expériences, formations, compétences…) ; boutons « Annuler » / « Créer la version traduite ». Rien n'est enregistré avant confirmation.
- Confirmer →
  1. `cvApi.create({ title: "{draft.title} ({EN|FR})", template_key, accent_color, font_family, font_size, line_spacing, language: target, content: translatedContent })` ;
  2. si `resume.has_photo`, copier la photo : `resumePhotoBlob(resume.id)` → `uploadResumePhoto(newId, new File([...]))` (best-effort, échec non bloquant) ;
  3. `selectCreated(newResume)`, passer à l'étape d'édition, avis « Version {EN|FR} créée. ».
- 503 → message inline existant (« Le service d'IA est momentanément indisponible. »), aucun CV créé, brouillon courant inchangé.

### 3.3 Portée des champs

**Traduits** : `basics.headline` ; `summary` ; `experiences[].title`, `.description`, `.achievements[]` ; `education[].degree`, `.description` ; `qualities[]` ; `interests[].name` ; `custom_sections[].title`, `.items[].title`, `.items[].subtitle`, `.items[].description`.

**Conservés tels quels** : identité/contact (`first_name`, `last_name`, `email`, `phone`, `address`, `city`, `country`, `linkedin_url`, `website`, `birth_date`, `nationality`, `driving_license`, `marital_status`) ; dates ; `company`, `school`, `location` ; URLs ; `skills[].name` ; `languages[].name` ; `certifications[].name/.issuer` ; `custom_sections[].items[].date` ; `section_order` ; `hidden_sections` ; `skills[].level/category`, `languages[].level`.

> Note : `custom_sections[].title` (intitulé de section) est traduit ; le rendu des autres titres de section reste piloté par `language` via `cvLabels`.

## 4. Fichiers touchés (indicatif)

- Backend : `app/modules/cv/schemas.py`, `app/modules/cv/ai_service.py`, `app/modules/cv/router.py`, `app/ai/llm.py`, `tests/test_cv_translate.py` (nouveau).
- Frontend : `lib/cv-api.ts`, `app/(dashboard)/cv/page.tsx`, `app/(dashboard)/cover-letters/page.tsx` (lecture `?letter=`), `e2e/cv.spec.ts` (ajouts), `e2e/cover-letters.spec.ts` (ajouts) selon existant.
- Docs : mise à jour de `docs/LIMITATIONS.md:65` (lettre désormais disponible ; ajouter la traduction).

## 5. Tests

- **Backend** (`tests/test_cv_translate.py`, faux provider patché au namespace du service) :
  - succès : prose/titres traduits, noms propres/dates/entreprises/compétences inchangés, `language` non modifié en base (endpoint non persistant), usage enregistré ;
  - JSON invalide → 503 ; provider `extractive` → 503 ; provider qui lève → 503 ;
  - même langue → 400 ; CV d'un autre utilisateur/inconnu → 404.
- **Frontend / E2E** :
  - raccourci lettre : clic → création liée → navigation → éditeur affiche la lettre (poste/entreprise préremplis) ;
  - traduction : mock 200 → modale d'aperçu → « Créer » → nouveau CV dans la liste avec langue cible + résumé traduit, original intact ; mock 503 → erreur visible, aucun CV créé.
- Suites existantes vertes (`pytest`, tests front, e2e) ; build complet.

## 6. Critères d'acceptation

1. Depuis un CV ouvert, le bouton « Lettre de motivation » crée une lettre liée (poste/entreprise saisis, ville préremplie) et ouvre l'éditeur ; « Générer avec l'IA » y produit un corps cohérent avec CV + poste, avec aperçu avant application.
2. Depuis un CV ouvert, « Traduire » produit un aperçu FR/EN ; « Créer la version traduite » crée un **nouveau** CV dans la langue cible, structure et mise en forme conservées, noms propres/dates/compétences intacts, CV d'origine inchangé.
3. Indisponibilité IA (provider extractive/échec/JSON invalide) → 503 clair, aucune création, édition manuelle toujours possible.
4. Isolation utilisateur respectée (404 sur CV étranger) ; mêmes langue → 400.
5. Toutes les suites passent ; build complet ; `/cv` et `/cover-letters` en 200.

## 7. Limites connues

- Traduction et lettre dépendantes du LLM local (`mistral` par défaut) : qualité variable, pas de vérification factuelle automatique ; d'où l'aperçu et l'interdiction d'inventer dans les prompts.
- Traduction synchrone bloquante (timeout provider 120 s) ; pas de streaming.
- Repli par champ : un champ non traduit reste dans la langue d'origine (pas d'échec global), signalé par simple revue visuelle.
- Copie de photo best-effort (échec silencieux non bloquant).
- Hors périmètre : autres langues que FR/EN, traduction des lettres, historique de versions, export bilingue combiné.
