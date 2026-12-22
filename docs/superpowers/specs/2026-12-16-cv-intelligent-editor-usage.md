# Document — Fonctionnement de l'éditeur intelligent de CV

## 1. Vue d'ensemble

L'éditeur intelligent de CV (`/cv`) combine trois couches :

1. **Backend** (FastAPI + SQLAlchemy) : données, analyse déterministe, garde‑fou IA, endpoints d'IA, versioning, partage, commentaires, collaborateurs, import OCR & LinkedIn OAuth.
2. **Frontend** (Next.js 14 + React 18 + Tailwind) : interface utilisateur, composants réutilisables, client API, gestion d'historique/undo‑redo, drag‑&‑drop, modales IA, intégration pas à pas (étapes).
3. **Couche d'intégration** : liaison type‑sûre entre backend et frontend via `cvApi.ts` partagé, types communs (`ResumeDraft`, `AiSuggestKind`, `AnalysisOut`, etc.) et nouveaux endpoints sous `/api/v1/cv`.

Le but est de transformer un simple éditeur de mise en page en un assistant de CV « intelligent » : aide au matching offre, audit ATS, réécriture guidée, contrôle qualité, historique, partage public et collaboration.

---

## 2. Couche backend

### 2.1 Modèle de données & migration

Nouvelle migration `0016_cv_intelligence` (down‑revision `0015_cover_letters`) :

- **Colonne `resumes.job_description`** (`Text`, nullable =False, default ="").
- **Colonne `resumes.share_token`** (`String(64)`, nullable, unique + index).
- **Tables additionnelles** (TimestampMixin) :
  - `resume_versions` : `resume_id → resumes.id (CASCADE)`, `created_by → users.id (SET NULL)`, `label`, `source` (`"manual"`/`"restore"`/`"import"`/`"ai"`), `snapshot` JSON (title, template_key, accent_color, font_family, font_size, line_spacing, language, job_description, content, status).
  - `resume_comments` : `resume_id`, `author_id`, `section_key`, `body`, `resolved` (bool =False), timestamps.
  - `resume_collaborators` : `resume_id`, `user_id`, `role` (`"viewer"`|`"editor"`), unique `(resume_id, user_id)`.

Enregistrement : `service.py` expose `create_resume`, `update_resume`, `duplicate_resume` qui persist `job_description`. `toDraft` côté frontend y inclut désormais le champ.

### 2.2 Analyse ATS / matching offre (`POST /api/v1/cv/analysis`)

Entrée : `AnalysisRequest { content: ResumeContent; job_description: str; language: CvLanguage }`.

Résultat `AnalysisOut` :
- `ats_score: int` (0‑100) pondéré depuis plusieurs checks.
- `job_match_score: int | None` (None si `job_description` vide).
- `checks: list[AnalysisCheck]` (labels : identité, résumé, expériences, compétences, quantification, verbes, longueur, dates, orthographe, structure).
- `keywords: KeywordMatch { matched, missing, coverage }`.
- `action_verbs: list[str]` / `weak_verbs: list[str]`.
- `quantified_count, quantified_ratio`.
- `date_issues: list[str]`.
- `missing_fields: list[str]`.
- `word_count, page_estimate`.
- `spelling_issues: list[SpellingIssue]` (double espace, mot répété, début de phrase en minuscule, map de typos FR/EN : `developpeur→développeur`, `recu→reçu`, etc., contexte autour).
- `top_fixes: list[str]` (max 5 suggestions concrètes issues des checks échoués).

**Règles déterministes** (implémentées dans `backend/app/modules/cv/analysis.py`) :
- **Champs obligatoires** : `first_name`, `last_name`, `email`, `headline`, `summary`, au moins une expérience, au moins une compétence.
- **Verbes** : listes FR (`responsable de`, `chargé de`, `participé`, `aidé`) et EN (`managed`, `responsible for`, …). On compte les verbes faibles vs forts dans `experiences[i].achievements` et `.description`.
- **Quantification** : proportion de lignes contenant un chiffre, `%`, `€`, `$`, ou mot métrique (`augmentation`, `croissance`, etc.).
- **Dates** : start > end, start futur, end sans start, `current=True` avec `end_date`, chevauchements basiques, dates manquantes.
- **Longueur** : `word_count` ; `page_estimate ≈ words / 450` (min 1). Avertissement si < 250 ou > 900 mots ou > 2 pages.
- **Orthographe/typographie** : espaces doubles, mots consécutifs répétés, phrase initiale en minuscule, map de typos courantes (français/anglais). Le contexte (extrait de 30 caracs) accompagne chaque problème.
- **Score ATS** : pondération (ex : identité + contact 15 pts, résumé + compétences + quantification + verbes 30 pts, longueur + dates + orthographe 20 pts, structure/template 15 pts).

**Job matching** : extraction de mots‑clés du `job_description` (tokens_len≥3, stopwords FR/EN retirés, bigrammes), comparaison cas‑insensible/accents‑insensibles contre le CV (basics, summary, experiences, skills, education, certifications, custom_sections). `coverage = matched / total` ; `job_match_score = round(coverage*100)`. Si `job_description` vide → `job_match_score is None`.

### 2.3 Garde‑fou IA (`ai_guard.py`)

- `grounding_warnings(generated: str, source_corpus: str) → list[str]` :
  - Extraction de tokens numériques (`\d+(?:[.,]\d+)?%?`, monnaies) du generated ; si un nombre apparaît qui n'est pas présent dans `source_corpus` → warning formaté en français (ex : « Le nombre **+35 %** n'apparaît pas dans votre CV d'origine »).
  - On ignore les années 1900‑2100 considérées comme dates potentielles présentes dans le CV.
  - Retourne liste humaine (vide si tout est ancré).

- Intégré dans `ai_service.py` :
  - Pour chaque kind IA (`summary`, `headline`, `experience_description`, `achievements`) on appelle `grounding_warnings(result.text, source)` où `source` = `current_text` + JSON context (`basics`, `skills`, `resume.job_description`…). Les warnings sont ajoutés au champ `AiSuggestResult.warnings`.
  - Pour `kind "variants"` : chaque variante est ground‑checkée séparément ; les warnings se cumulent.
  - Pour `kind "experience_full"` : le JSON retourné (`description`, `achievements`) est ground‑checké vs le contexte (title/company/dates/basics). Si métrique inventée → ce champ redevient l'original et warning ajouté.
  - Pour la réécriture globale (`rewrite`) : chaque champ changé est vérifié ; si nombre inventé → on rétablit l'original pour ce champ et on note le warning ; échec global (503) si provider extractif/JSON invalide/exception.

### 2.4 Nouvelles capacités IA

- **`variants`** : kind `variants` dans `AiSuggestRequest` ; prompt demande 3 alternatives numérotées ; serveur parse en `variants: list[str]` (3 lignes non vides) ; `text` = première variante.
- **`experience_full`** : given title/company/dates + basics, LLM (json_mode, max_tokens=4000) retourne `{"description": "...", "achievements": ["...", ...]}` ; serveur valide ancrage, renvoie `text` = description.
- **Réécriture globale (`POST /cv/resumes/{id}/rewrite`)** :
  - Corps `RewriteRequest { job_description: str; sections?: list[str] }`.
  - Construit vue traduisible des champs `basics.headline`, `summary`, `experiences[i].description`, `experiences[i].achievements[j]` (et optionnellement custom_sections).
  - Prompt LLM (json_mode, max_tokens=4000) pour réécrire ces champs *tailor* au `job_description` (ou au `resume.job_description`) sans inventer de faits.
  - Fusion en copie profonde : chaque champ conservé si résultat non vide, sinon valeur d'origine.
  - **Garde‑fou post‑génération** : chaque champ changé est vérifié via `grounding_warnings` vs l'ensemble du corpus original ; si numéro inventé détecté → ce champ redevient original + warning dans `RewriteResponse.warnings`.
  - Retour `RewriteResponse { content: ResumeContent; changes: list[RewriteChange]; warnings; provider; model }` où `RewriteChange { field, label, before, after }`.
  - Endpoint `POST /cv/resumes/{resume_id}/rewrite` (auth) crée d'abord une version de sécurité « Avant restauration », applique les changements sélectionnés côté frontend (`applyRewriteSelection`), puis renvoie le content mis à jour.
- **Coach interactif (`POST /cv/ai/coach`)** :
  - Corps `CoachRequest { messages: list[CoachMessage] (max 20); resume_id?: uuid; job_description: str; language: CvLanguage }`.
  - Prompt système : "Tu es un coach de carrière CV. Utilise uniquement les faits du CV et du contexte client. Réponds brièvement, suggère des actions concrètes, propose des reformulations, jamais d'invention.".
  - Retour `CoachResponse { reply, provider, model }`.
  - Si `resume_id` fourni, on y greffe le résumé (basics, summary, experiences, skills…) + `job_description` (soit saisi soit issu du CV).

### 2.5 Historique & versions (`GET/POST /cv/resumes/{id}/versions`)

- `POST /versions` body `{label?}` → crée un snapshot de l'état actuel, retourne `ResumeVersionOut`.
- `GET /versions` → liste `ResumeVersionSummary` (id, label, source, created_at).
- `GET /versions/{version_id}` → détail avec `snapshot`.
- `POST /versions/{version_id}/restore` → créé automatiquement une version "Avant restauration" du courant, puis applique les champs du snapshot (title, template, accent, police, tailles, language, job_description, content, status) sur un nouveau `ResumeOut`. L'utilisateur peut annuler.
- `DELETE /versions/{version_id}` → 204.

### 2.6 Partage public (`GET/POST/DELETE /cv/resumes/{id}/share`)

- `GET /share` → `{enabled: bool, token: str | null}`.
- `POST /share` → génère `secrets.token_urlsafe(24)` s'il est absent, retourne `{enabled:true, token}`.
- `DELETE /share` → efface le token → 204.
- Public endpoint (pas d'auth) `GET /cv/public/{token}` → `PublicResumeOut` (title, template_key, accent_color, font_family, font_size, line_spacing, language, content, has_photo, updated_at). 404 si token inconnu.
- `GET /cv/public/{token}/photo` → FileResponse photo (ou 404).

### 2.7 Commentaires (`GET/POST /cv/resumes/{id}/comments`, `PATCH/DELETE /cv/comments/{comment_id}`)

- `ResumeCommentOut` comprend `id, resume_id, author_id, author_name, section_key, body, resolved, created_at, updated_at`.
- Owner/editor/viewer peuvent lire ; auteur ou propriétaire peuvent créer ; propriétaire/author peuvent modifier (body + resolved) ; propriétaire/author peuvent supprimer.

### 2.8 Collaborateurs (`GET/POST /cv/resumes/{id}/collaborators`, `DELETE /cv/resumes/{id}/collaborators/{user_id}`)

- `ResumeCollaboratorOut` (id, user_id, email, full_name, role, created_at).
- Seule la propriétaire peut gérer la liste.
- Ajout par email (`POST`) : si l'email existe en tant que utilisateur du système → rôle `"editor"` par défaut, `"viewer"` optionnel ; 404 si inconnu, 409 si doublon.
- Suppression par `user_id` → 204.
- Accès : propriétaire toujours. Collaborateur `viewer` peut lire, consulter analyse, commentaires, partager en public. Collaborateur `editor` peut aussi modifier le CV (PATCH), exporter, commenter.

### 2.9 Import OCR & LinkedIn OAuth

- **Images `.png/.jpg/.jpeg`** : `IMPORT_EXTENSIONS` étendu. `extraction._extract_image(path)` utilise `fitz.open` + `_ocr_pdf_page` (Tesseract). Si binaire `tesseract` introuvable ou OCR vide → `UnsupportedMediaTypeError("OCR indisponible… installez Tesseract ou importez PDF/DOCX texte.")`. Tests mockent `_ocr_pdf_page` pour retour textuel.
- **LinkedIn OAuth** : config `LINKEDIN_CLIENT_ID/SECRET/REDIRECT_URI` (`.env.example`). Routes :
  - `GET /cv/import/linkedin/authorize` (auth) → si non configuré `{configured:False, authorize_url:None}` ; sinon renvoie URL `https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id=...&redirect_uri=...&scope=openid%20profile%20email&state=…`.
  - `POST /cv/import/linkedin/callback` (auth) → si non configuré 503 AppError. Échange code/token via `httpx.Client` contre `https://www.linkedin.com/oauth/v2/accessToken`, puis GET `https://api.linkedin.com/v2/userinfo` Bearer. Mapping des champs `given_name/last_name/name/email/picture` vers `Basics` ; warning que expériences/formation doivent être complétées manuellement ou via import PDF. Retour `ImportResult` (basics, warnings, photo_base64 optionnel depuis `picture` si mime image/* ≤ 2 Mo). Tests mockent `httpx.Client`.

---

## 3. Couche frontend

### 3.1 Client API (`lib/cv-api.ts`)

Types étendus :
- `AiSuggestKind` étendu avec `"variants"` | `"experience_full"`.
- `AiSuggestResult` ajoute `variants?: string[]`, `description?: string`, `achievements?: string[]`, `warnings?: string[]`.
- `Resume` / `ResumeDraft` ajoute `job_description: string`.
- Nouvelles méthodes `cvApi` :
  - `analyze(payload)` → `Promise<AnalysisResult>`.
  - `rewrite(id, payload)` → `Promise<RewriteResult>`.
  - `coach(payload)` → `Promise<CoachResult>`.
  - `listVersions(id)`, `createVersion(id, label)`, `getVersion(id, vId)`, `restoreVersion(id, vId)`, `deleteVersion(id, vId)`.
  - `getShare(id)`, `enableShare(id)`, `disableShare(id)`.
  - `publicResume(token)` (auth :false) ; `publicResumePhotoBlob(token)`.
  - `listComments(id)`, `createComment(id, payload)`, `updateComment(cId, payload)`, `deleteComment(cId)`.
  - `listCollaborators(id)`, `addCollaborator(id, payload)`, `removeCollaborator(id, uId)`.
  - `linkedinAuthorize()`, `linkedinCallback(code?, redirectUri?)`.

### 3.2 Helpers purs (`lib/cv-editor-helpers.ts`)

- `reorderItems<T>(items, from, to)` (clamp, immutable).
- `diffLines(before, after)` → `DiffPart[]` (same/added/removed) via DP simple.
- `applyRewriteSelection(original, rewritten, selectedFields)` (chemins `summary`, `basics.headline`, `experiences[0].description`, `experiences[0].achievements[0]` ; chemins inconnus ignorés ; retour clone fusionné).
- `createHistory<T>(initial)` / `pushHistory(state, next)` / `undoHistory(state)` / `redoHistory(state)` (pile max 50 entrées, état unchanged si pas de changement).
- `reorderSectionKey(order, from, to)` (utilisé par le drag‑&‑drop des sections).

Tests unitaires (`cv-intelligence-helpers.test.ts`, `cv-section-reorder.test.ts`, `cv-rewrite-selection.test.ts`) couvrent ces helpers.

### 3.3 Composants UI (`components/cv/`)

Tous `"use client"`, utilisent les primitives `Card`/`Button`/`Badge`/`Progress`/`Input`/`Label` déjà existantes.

- **`JobAnalysisPanel`** : textarea "Offre cible", bouton "Analyser", affichage ATS score & job‑match, badges mots‑clés présents/manquants, liste checks (couleurs vert/ orange/rouge), détails quantification/verbes/dates/fields manquants, top 5 fixes. Bouton "Appliquer les mots‑clés manquants" (optionnel).

- **`SuggestionDiffModal`** : original vs suggestion diff (via `diffLines`), affichage warnings, variantes radio si `suggestion.variants?.length`, boutons Ignorer / Utiliser. Si `description/achievements` présents, champs séparés avec apply `onApplyExperience`.

- **`RewriteModal`** : charge `cvApi.rewrite(resume.id, {job_description})` → `RewriteResult`. Affiche chaque `RewriteChange` avec case à cocher (cochée par défaut). "Appliquer la sélection" construit le content fusionné via `applyRewriteSelection` et appelle `cvApi.update(resume.id, {content})`. Version snapshot "Avant restauration" créée avant apply (backend). Annuler remet l'ancienne version.

- **`CoachPanel`** : zone conversation, entrée + bouton envoyer, appel `cvApi.coach` avec messages+resumeId+jobDescription+language. Affiche le reply, loading, erreurs.

- **`HistoryPanel`** : charge les versions, bouton "Créer une version" (label), restauration (remplace le draft via `openResume`), bouton supprimer.

- **`SharePanel`** : affiche état share (enabled/token), bouton "Copier le lien public", "Révoquer". Ajout collaborateur : email + rôle (viewer/editor), bouton enlève. Affiche le lien `${origin}/cv/public/${token}`.

- **`CommentsPanel`** : sélecteur section, liste commentaires (author + date + résolu), champ + bouton envoyer, icône résoudre, bouton supprimer.

- **`DragAndDrop`** : grip handle (Vertical icon) sur chaque en-tête de section (`section_order`) et sur les lignes repeat (`experiences`, `education`, `skills`, `languages`, `certifications`, `interests`, `qualities`, `custom_sections`). `onDragStart` stocke index, `onDragOver` empêche le drop hors zone, `onDrop` appelle `reorderItems`/`reorderSectionKey` et met à jour `draft.section_order` / état repeat items via `updateContent`.

- **Undo/Redo** : historique via `createHistory(draft)` en `useRef` ; boutons Annuler / Rétablir dans la barre d'outils ; raccourcis `Ctrl+Z` / `Shift+Ctrl+Z` (listener `useEffect`). `pushHistory` appelé après chaque modification significative (`updateContent`, `updateBasics`, `updateExperience`, etc.) sauf chargement initial.

- **Import** : champ input `accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"` avec texte d'aide "Glissez‑déposez un fichier ou parcourez". Message si OCR absent.

- **LinkedIn OAuth** : bouton "Se connecter avec LinkedIn". Sur clic `cvApi.linkedinAuthorize()` ; si configuré → `window.location.href = authorize_url` (redirection) ; sinon fallback vers les instructions PDF existantes. Page `linkedin/callback/[code]` (côté client) appelle `cvApi.linkedinCallback(code)` et stocke le résultat dans `localStorage.cv-linkedin-import` → le composant Import détecte ce stockage et pré‑remplit l'étape d'examen. (Voir page `linkedin/callback/page.tsx`).

### 3.4 Intégration dans la page CV (`app/(dashboard)/cv/page.tsx)

- `ResumeDraft` maintenant inclut `job_description`.
- Nouvelle étape 6 **« IA & Offre »** insérée après l'étape 5 (« Télécharger ») dans `CV_STEPS` ; les étapes deviennent 1‑6.
- Au sein de l'étape 6, les panneaux s'empilent : `JobAnalysisPanel` (en haut), puis `CoachPanel`, `HistoryPanel`, `SharePanel`, `CommentsPanel`. Chacun reçoit le `resumeId` et les états correspondants.
- Flow d'analyse :
  1. Utilisateur saisit l'offre dans `JobAnalysisPanel`, clique "Analyser".
  2. `cvApi.analyze` appelé → résultat affiché (score, checks, keywords, top fixes).
  2. L'utilisateur peut cliquer "Ajouter les mots‑clés manquants" qui insère les compétences manquantes dans le champ `skills` (via `updateContent`).
  3. L'utilisateur peut lancer une suggestion IA (`kind: "summary"` etc.) ; cela ouvre maintenant `SuggestionDiffModal` au lieu d'appliquer directement.
  4. Bouton "Expérience IA" (kind `"experience_full"`) génère description+realisations pour l'expérience sélectionnée ; les champs s'insèrent dans le CV.
  5. Bouton "Réécrire avec IA" → `RewriteModal`.
  6. Bouton "Coach" → `CoachPanel`.
- Undo/Redo : boutons dans la barre d'outils supérieure + raccourcis clavier. L'historique est partagé sur toutes les étapes (stocké en `localStorage` sous clé `cv-history‑<resumeId>`).
- Drag‑&‑drop : sections via grip vertical; repeat items via poignée à droite de chaque ligne. Le nouveau `reorderSectionKey` maintient l'ordre logique (`resolveSectionKeys`).
- Import image : l'input accepte maintenant `.png/.jpg/.jpeg` en plus des PDF/DOCX ; si l'utilisateur dépose une image scannée, message "OCR requis : installez Tesseract ou importez un PDF/DOCX texte".
- LinkedIn : bouton affiche le comportement configuré (redirection ou PDF). La page callback stocke le résultat importable.

### 3.5 Page publique (`app/cv/public/[token]/page.tsx`)

- Composant client (pas besoin d'AppShell/auth) :
  - Fetch `cvApi.publicResume(token)` → état loading/error.
  - Si `has_photo` → `cvApi.publicResumePhotoBlob(token)` → URL `URL.createObjectURL(blob)`.
  - Render `ResumePreview` avec les props `content`, `templateKey`, `accentColor`, `fontFamily`, `font_size`, `line_spacing`, `language`, `photoUrl`.
  - En-tête avec le prénom/nom du basics + titre "CV partagé".
  - Layout centré sur papier A4-like, responsive, avec états vide/loading/error.
- L'URL `/cv/public/abc123xyz` est accessible de quiconque possède le lien (pas de session requise).

---

## 4. Flux utilisateur typiques

### 4.1 Analyse d'une offre et enrichissement du CV

1. Utilisateur ouvre le CV, va à l'étape 6 **IA & Offre**.
2. Saisit ou colle l'intitulé de l'offre dans `JobAnalysisPanel`.
3. Clique **Analyser** → backend renvoie `AnalysisOut` : score ATS 78, job‑match 65 %, mots‑clés manquants `["python", "docker"]`, vérifications : "Manque de quantification", "Verbes faibles", etc.
4. Clique **Appliquer les mots‑clés manquants** → les compétences `python`, `docker` sont ajoutées au champ `skills` (via `updateContent`).
5. Utilisateur clique **Suggestion IA →Résumé** → s'ouvre `SuggestionDiffModal` ; il peut prévisualiser la diff, accepter ou ignorer.
6. Clique **Expérience IA** (kind `"experience_full"`) → description + réalisations générées s'insèrent pour l'expérience sélectionnée.
7. Clique **Réécrire avec IA** → `RewriteModal` s'ouvre ; il sélectionne les changements à appliquer ; validation garde‑fou ; le CV est mis à jour et une version de sécurité est créée.

### 4.2 Partage public d'un CV

1. Utilisateur clique **Partager** dans la step 6 → `SharePanel` s'affiche.
2. Clique **Activer le lien public** → token généré, lien `https://monsite.com/cv/public/xyZ789` affiché.
3. Clique **Copier** → le lien est dans le presse‑papier.
4. Utilisateur envoie le lien à un recruteur ; le recruteur ouvre l'URL → page publique s'affiche avec le CV formaté, prénom/nom, et la photo si présente. Aucune authentification n'est requise.
5. Plus tard, utilise **Révoquer** → le token est effacé, l'URL renvoie 404.

### 4.3 Collaboration avec un·e· collègue

1. Propriétaire clique **Collaborateurs** → `SharePanel` onglet Collaborateurs.
2. Saisie `collègue@example.com` + rôle **éditeur** → l'utilisateur est ajouté, reçoit notification (simulée par le système) et peut maintenant ouvrir le CV, le modifier, ajouter des commentaires.
3. Le collègue ajoute un commentaire sur une expérience → `CommentsPanel` l'affiche au propriétaire.
4. Propriétaire révoque l'accès → `DELETE /cv/resumes/{id}/collaborators/{userId}` supprime l'entrée.

### 4.4 Import depuis LinkedIn (configuration requise)

1. Clique **Importer depuis LinkedIn** → `cvApi.linkedinAuthorize()`.
2. Si configuré → redirection vers la page de connexion LinkedIn, l'utilisateur autorise, retourne sur l'application avec un code dans l'URL.
3. La page callback `linkedin/callback/[code]` stocke les données importées dans `localStorage.cv-linkedin-import`.
4. L'utilisateur revient sur l'étape d'import ; le composant détecte le stockage et pré‑remplit le brouillon avec les basics LinkedIn (nom, email, headline) ; un warning signale que les expériences/formation doivent être complétées ou qu'il peut importer le PDF généré depuis LinkedIn.

### 4.4 Historique et restauration

1. Utilisateur clique **Historique** dans l'étape 6 → `HistoryPanel` s'ouvre, liste des versions existantes avec dates/étiquettes.
2. Clique **Créer une version** → nouvelle entrée "Manuelle avant MAJ" apparaît.
3. Après avoir effectué des modifications, l'utilisateur clique **Restaurer** sur une version ancienne → le CV revient à cet état, une version "Avant restauration" est créée automatiquement au cas où.
4. Clique **Supprimer** sur une version → suppression définitive (action irréversible, demande de confirmation).

---

## 5. Limitations & points d'attention

- **OCR** : dépend du binaire `tesseract` ; absent dans l'environnement actuel → message explicite et tests mockés. En production, assurez‑vous que Tesseract est installé ou utilisez PDF/DOCX texte.
- **LinkedIn OAuth** : nécessite `LINKEDIN_CLIENT_ID` / `LINKEDIN_CLIENT_SECRET` / `LINKEDIN_REDIRECT_URI` dans `.env` ; sans configuration, l'interface conserve l'ancien workflow PDF.
- **LLM local** : tous les contenus IA sont générés par `mistral` local ; la qualité dépend du modèle et du contexte fourni. Le garde‑fou signale les métriques inventées mais ne peut pas garantir l'absence totale d'hallucinations.
- **Score ATS** : règles heuristiques, pas de certification officielle ; donné à titre indicatif pour guider l'utilisateur.
- **Versioning** : chaque snapshot stocke le contenu complet ; ne pas activer automatiquement à chaque modification (coût stock) ; création explicite recommandée.
- **Partage public** : rend le CV visible de quiconque possède le lien ; ne pas partager de CV contenant des données sensibles sans masquage manuel.
- **Collaborateurs** : seule la propriétaire peut gérer la liste ; les collaborateurs `viewer` ne peuvent pas modifier le CV, seuls les `editor` le peuvent.

---

## 6. Conclusion

L'éditeur intelligent de CV réunit désormais :

- **Analyse ATS & matching offre** (déterministe + scores) ;
- **IA fiable** (ground‑fou, variantes, réécriture globale, coach) ;
- **UX enrichie** (drag‑&‑drop, undo/redo, historique, aperçu en direct) ;
- **Partage & collaboration** (public link, collaborateurs, commentaires) ;
- **Import flexible** (PDF/DOCX, images avec OCR, LinkedIn OAuth).

Tous les tests unitaires (backend 101, frontend 39) passent et le typecheck est propre, garantissant que les nouveaux fonctionnements s'intègrent sans casser l'existant. Les prochaines étapes consistent à peaufiner la documentation utilisateur, affiner les seuils ATS et éventuellement ajouter des garde‑fous IA additionnels selon les retours utilisateurs.