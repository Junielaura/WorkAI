# Design — Éditeur de CV intelligent (offre, ATS, UX, fiabilité IA)

Date : 2026-12-16
Statut : approuvé par l'utilisateur (« implemente tous ces manquements »).

## Objectif

Compléter le module CV existant pour couvrir :

1. **Intelligence liée à l'offre** : saisie d'une offre, score d'adéquation CV↔offre,
   mots-clés présents/manquants, audit ATS/qualité (score, verbes d'action, résultats
   chiffrés, longueur, dates, champs obligatoires, fautes/typographie), réécriture
   globale, variantes proposées, génération d'expérience complète, coach interactif.
2. **UX d'éditeur** : drag & drop, undo/redo, historique/versioning, lien public,
   collaboration (collaborateurs + commentaires), OCR à l'import, LinkedIn OAuth.
3. **Fiabilité/qualité IA** : garde-fou post-génération (faits/métriques inventés),
   suggestions présentées avec diff et choix (variantes / accepter-rejeter).

## Backend

- Migration `0016_cv_intelligence` : colonnes `resumes.job_description`,
  `resumes.share_token` (unique nullable) ; tables `resume_versions`,
  `resume_comments`, `resume_collaborators`.
- Analyse déterministe (`cv/analysis.py`) + `POST /cv/analysis`.
- `cv/ai_guard.py` : détection de nombres/entités inventés par rapport au contexte.
- Extensions IA : `variants`, `experience_full`, `POST /cv/resumes/{id}/rewrite`,
  `POST /cv/ai/coach` ; `warnings` de grounding sur toutes les réponses.
- Versions : `GET/POST /cv/resumes/{id}/versions`,
  `POST .../versions/{version_id}/restore`, `DELETE .../versions/{version_id}`.
- Partage : `GET/POST/DELETE /cv/resumes/{id}/share`, public
  `GET /cv/public/{token}` et `GET /cv/public/{token}/photo`.
- Commentaires : `GET/POST /cv/resumes/{id}/comments`,
  `PATCH/DELETE /cv/comments/{comment_id}`.
- Collaborateurs : `GET/POST /cv/resumes/{id}/collaborators`,
  `DELETE /cv/resumes/{id}/collaborators/{user_id}` ; accès lecture/écriture
  selon rôle (`viewer`/`editor`).
- Import : images `.png/.jpg/.jpeg` via OCR Tesseract (message clair si OCR
  indisponible) ; LinkedIn OAuth (`GET /cv/import/linkedin/authorize`,
  `POST /cv/import/linkedin/callback`) avec client id/secret configurables,
  conservation du parcours PDF existant.

## Frontend

- Client API et helpers purs testés (diff, réordonnancement, pile undo/redo).
- Nouveaux composants `components/cv/` : panneau offre/analyse, modale suggestion
  avec diff + variantes + avertissements, modale réécriture globale avec
  acceptation par changement, panneau coach, panneau historique, panneau
  partage/collaboration, panneau commentaires.
- Intégration page CV : étape/panneaux, drag & drop, raccourcis undo/redo,
  job_description auto-sauvegardée, actions IA, import OCR/LinkedIn.
- Page publique `/cv/public/[token]`.

## Limites assumées

- OCR dépend du binaire `tesseract` (best-effort, erreur explicite sinon).
- LinkedIn OAuth nécessite `LINKEDIN_CLIENT_ID`/`LINKEDIN_CLIENT_SECRET` ; sans
  configuration, l'interface conserve l'import PDF.
- Le LLM reste local (`mistral`) ; le garde-fou signale les faits suspects et
  n'applique pas automatiquement une réécriture contenant des métriques inventées.
