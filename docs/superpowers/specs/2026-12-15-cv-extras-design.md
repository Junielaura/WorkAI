# Design — Phase 3 : exemples par métier + suggestions IA + lettre de motivation

Date : 2026-12-15
Statut : approuvé dans le programme complet P1→P2→P3 (2026-12-15), en attente de relecture du spec.
Périmètre : frontend (exemples, boutons IA, page lettres) + backend (endpoint IA CV, module lettre minimal dans le domaine CV, migration). Aucun commit sans confirmation explicite.
Base : audit `explore` du 2026-12-15 (LLM infra existante, patterns copilot/assistant, flux création CV).

## 1. Contexte (constats vérifiés)

- **LLM déjà en place** : `backend/app/ai/llm.py` (provider Ollama `mistral` par défaut, timeouts 3s/120s, `get_llm_provider()`), utilisé par assistant/copilot avec metering `record_usage`. Aucun endpoint `/ai` n'existe. Le provider `extractive` (défaut en tests/dev) **ne génère pas** : il renvoie un message d'abstention — à traiter comme indisponible pour les suggestions.
- **Création de CV** : `cvApi.create(payload)` accepte tout contenu valide ; `generateImport("new")` montre le payload complet à cloner. `emptyResumeContent` + `selectCreated` gèrent la suite (étape 1 du flux guidé).
- **Aucune lettre de motivation** n'existe (documenté dans `docs/LIMITATIONS.md:65`). Le module CV (modèle user-scoped, service, router, renderers PDF/DOCX, exports) est le patron à cloner ; dernière migration = `0014_cv_templates`.
- Limites connues : `LLM_MAX_TOKENS=800` global (tronquerait une lettre), pas d'options par appel dans le Protocol LLM, pas de streaming, pas d'erreur 503 dans la taxonomie (`core/errors.py`).

## 2. Exemples de CV par métier (frontend statique)

- Nouveau `frontend/lib/cv-examples.ts` : `CV_EXAMPLES: { id, jobLabel, title, suggestedTemplate, content: ResumeContent }[]` — **6 métiers FR** fictifs et complets (même forme que `SAMPLE_RESUME_CONTENT`, gardée par des tests type `cv-sample.test.ts` : basics non vides, ≥1 expérience avec achievements, etc.) : Data Analyst, Développeur Web, Commercial, Comptable, Infirmier, Designer graphique (noms/adresses fictifs type `example.com`, aucune donnée réelle).
- Points d'entrée :
  - Carte d'état vide (« Créez votre premier CV ») : 3ᵉ bouton « Partir d'un exemple ».
  - Bouton header « Exemples » (toggle, miroir d'« Importer »).
  - Panneau listant les exemples avec vignette `ResumePreview` (contenu de l'exemple, réglages suggérés) + bouton « Utiliser cet exemple ».
- Action : `cvApi.create({ title, template_key: suggestedTemplate, accent_color/font par défaut du template, content: structuredClone(exemple.content) })` puis `selectCreated` (flux guidé étape 1, comme une création normale). Aucun changement backend.

## 3. Suggestions IA (endpoint CV + boutons explicites)

**Backend** — nouvel endpoint dans le router CV (auth `get_current_user`, patron du module CV) :

```
POST /api/v1/cv/ai/suggest
Request:  { kind, language, current_text?, context }
Response: { text, provider, model }
```

- `kind` ∈ `summary | headline | experience_description | achievements | cover_letter`.
- `context` : objet libre borné par kind (les champs existants du CV concerné envoyés par le frontend : basics/headline/expériences…) — le serveur ne relit pas le CV en base pour les suggestions de texte (sauf `cover_letter`, §5, qui reçoit `resume_id` et charge le CV de l'utilisateur).
- Service `cv/ai_service.py` (ou fonctions dans `cv/service.py`) : prompt système FR (ne jamais inventer employeurs/dates/métriques ; utiliser « [à préciser] » ; reformuler/compléter uniquement depuis les faits fournis), messages `[system, user]` façon assistant ; `get_llm_provider().chat(...)` importé dans le module service (patchable en test comme copilot) ; metering `record_usage(operation="cv.suggest.<kind>")` via le recorder existant.
- **Erreurs** : nouvelle `ServiceUnavailableError` (503, code `ai_unavailable`) dans `core/errors.py`. Levée quand : provider lève (connectivité/timeout), completion vide, **ou provider `extractive`** (détecté via `result.provider == "extractive"`). Jamais de texte d'abstention renvoyé comme suggestion.

**Extension provider** : `chat(..., max_tokens: int | None = None)` ajouté au Protocol + `OllamaChatProvider` (threadé vers `options.num_predict`, défaut = setting actuel) ; `ExtractiveChatProvider` ignore le paramètre. Rétrocompatible pour copilot/assistant.

**Frontend** (page CV) :

- Bouton « Suggestion IA » (icône `Sparkles`) sur : panneau Profil (summary), description d'expérience, achievements d'expérience. Clic → appel → **modale d'aperçu** (texte suggéré, boutons « Utiliser » / « Ignorer ») → « Utiliser » écrit via les mutateurs existants (`updateContent`/`updateExperience`). Jamais d'auto-application.
- Erreur 503 : message inline via le mécanisme d'erreur existant (« Le service d'IA est momentanément indisponible. »), édition manuelle inchangée.
- Pendant l'appel : bouton en chargement, champs non bloqués ailleurs que le bouton.

## 4. Lettre de motivation (module minimal dans le domaine CV)

**Modèle** (`cv/models.py`, migration `0015_cover_letters.py`, `down_revision="0014_cv_templates"`) :

- `CoverLetter` : id UUID, `user_id` FK CASCADE indexé, `organization_id` FK SET NULL nullable, `resume_id` FK `resumes.id` SET NULL nullable, `title`, `recipient_name`, `recipient_company`, `recipient_address`, `job_title`, `city`, `body` (Text), `template_key`, `accent_color`, `font_family`, `status`. Enregistrement du modèle dans `app/db/models.py`.
- **Service** user-scoped cloné du CV : list/get (404 si autre utilisateur)/create/update/duplicate/delete + `export_letter_bytes(letter, fmt, basics?)`.
- **API** (router CV ou sous-router inclus dans l'aggregateur) :
  - `GET/POST /cv/cover-letters`, `GET/PATCH/DELETE /cv/cover-letters/{id}`, `POST /cv/cover-letters/{id}/duplicate`, `GET /cv/cover-letters/{id}/export?format=pdf|docx`.
  - Audit `cv.cover_letter.create` / `.export` comme le CV.
- **Renderers** : `render_letter_pdf` / `render_letter_docx` ajoutés à `renderers.py`, réutilisant `_pdf_styles`, `_p`, `PDF_FONTS`/`DOCX_FONTS`, marges A4/docx actuelles : en-tête expéditeur (basics du CV lié si présent, sinon champs de la lettre), lieu/date, destinataire, objet (« Objet : Candidature au poste de {job_title} »), corps découpé en paragraphes, formule de politesse « Veuillez agréer, Madame, Monsieur, l'expression de mes salutations distinguées. », signature (nom). Accent/typo depuis les champs lettre (défauts alignés CV).
- **IA lettre** : kind `cover_letter` du §3 avec `context.resume_id` : le service charge le CV de l'utilisateur, construit le prompt (profil + expériences/phrases clés + poste/entreprise destinataire fournis par le formulaire), `max_tokens=1500` via l'extension provider. Réponse = corps complet éditable (pas d'en-tête/signature générés — le rendu les compose).

**Frontend** :

- `frontend/lib/cover-letter-api.ts` (miroir de `cv-api.ts`, export blob inclus).
- Page `frontend/app/(dashboard)/cover-letters/page.tsx` : liste (colonne, pattern CV simplifié) + éditeur (titre, destinataire, poste, ville, corps textarea, lien CV source optionnel, boutons Export PDF/DOCX, bouton « Générer avec l'IA » qui remplit le corps via l'endpoint §3 puis laisse éditer), autosave débouncée copiée du CV.
- Entrée nav « Lettres de motivation » (`lib/nav.ts`, après « Mon CV ») + bouton d'accès depuis l'étape 5 du CV ? Non — page autonome suffit ; lien croisé dans la page CV seulement si trivial (différé).
- État vide : « Créer une lettre » (+ depuis un CV : pré-remplit expéditeur/poste si `resume_id` fourni en query — borné : sélection du CV dans la page suffit).

## 5. Tests

- **Unitaires frontend** : contenu des 6 exemples (schéma rempli : basics, expériences avec achievements, etc. — même garde que `cv-sample.test.ts`).
- **Backend** (`tests/test_cv_ai.py`, nouveau ou ajouts) : faux provider patché au namespace du service — succès (texte renvoyé, usage enregistré), provider qui lève → 503, provider extractive → 503, kind invalide → 422.
- **Backend lettres** (`tests/test_cover_letters.py`) : CRUD + isolation 404, export PDF/DOCX (magic bytes + texte présent via PyMuPDF/python-docx), migration appliquée en suite (create_all couvre le modèle en test).
- **E2E** : exemples (créer depuis un exemple → liste + éditeur visibles) ; suggestion IA (mock 200 → modale → Utiliser → champ mis à jour + PATCH autosave ; mock 503 → erreur visible, champ inchangé) ; page lettres (créer, éditer, exporter mocké). Mocks `page.route` existants comme patron.
- Suites complètes vertes + rebuild complet + smokes (endpoint IA avec provider extractive → 503 propre en conteneur ; lettre exportée réelle PDF/DOCX parsée).

## 6. Critères d'acceptation

1. Depuis l'état vide ou le header, démarrer un exemple métier produit un CV éditable pré-rempli dans le flux guidé (étape 1), sans erreur.
2. Les boutons de suggestion IA sur profil/descriptions produisent une modale d'aperçu ; « Utiliser » applique, « Ignorer » ne change rien ; indisponibilité IA = erreur claire, édition manuelle toujours possible.
3. Les lettres de motivation sont créables/éditables/exportables (PDF+DOCX), liées optionnellement à un CV, isolées par utilisateur ; génération IA depuis un CV fonctionnelle quand le provider est réel, 503 propre sinon.
4. Toutes les suites passent ; rebuild complet ; `/cv`, `/health` et la nouvelle page en 200.

## 7. Limites connues

- IA synchrone bloquante (timeout provider 120 s existant) : pas de streaming ; latence possible sur les suggestions longues/lettres.
- Modèle par défaut `mistral` local : qualité variable, aucune garantie factuelle — d'où modale d'aperçu et interdiction d'inventer dans le prompt (pas de vérification automatique des faits).
- `LLM_MAX_TOKENS` global relevé uniquement pour le kind lettre via le nouveau paramètre par appel ; les autres kinds restent à 800.
- Exemples statiques frontend (pas de base de données, pas d'édition admin) — assumé v1.
- Hors périmètre : offres d'emploi, alertes, suivi de candidatures, articles conseils (plateforme cv.fr, pas éditeur CV).
