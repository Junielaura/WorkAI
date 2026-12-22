# Spécification — Constructeur de CV (module `cv`)

- **Date** : 2026-12-14
- **Statut** : Approuvé (design validé par l'utilisateur)
- **Périmètre** : Backend FastAPI + Frontend Next.js de SmartWork AI

## 1. Contexte et objectif

Ajouter à la plateforme un **constructeur de CV** couvrant la couverture fonctionnelle d'un
outil type cv.fr (formulaire complet, aperçu en direct, modèles, export), avec :

1. création et édition de CV directement dans la plateforme ;
2. import d'un CV existant (PDF ou DOCX) ;
3. import depuis LinkedIn via un **parcours PDF guidé** (aucun scraping).

Les CV sont des **données personnelles** : ils sont privés à l'utilisateur, y compris vis-à-vis
des autres membres de son organisation.

## 2. Décisions verrouillées

| Sujet | Décision |
|-------|----------|
| Architecture | Module backend dédié `cv` + page frontend `/cv` |
| Import LinkedIn | Champ URL → validation → **instructions d'export PDF** (`Plus → Enregistrer au format PDF`) → import PDF. **Aucun scraping.** |
| Confidentialité | **Privé par utilisateur** (`user_id`), pas de visibilité org ni admin |
| Nombre de CV | **Plusieurs CV nommés** par utilisateur, avec **auto-save** du brouillon |
| Formats d'import | **PDF + DOCX** (texte uniquement, pas d'OCR) |
| Formats d'export | **PDF + DOCX** |
| Inspiration cv.fr | Couverture fonctionnelle uniquement ; **aucun modèle/asset propriétaire copié** |

## 3. Périmètre

### Inclus (MVP)
- CRUD de CV personnels, multi-CV, duplication, suppression.
- Formulaire complet : identité, photo, profil, expériences, formation, compétences, langues,
  certifications, centres d'intérêt, sections personnalisées.
- Aperçu temps réel, auto-save, sélection de modèle, couleur d'accent, police.
- Export PDF et DOCX.
- Import PDF/DOCX avec écran de revue éditable.
- Parcours LinkedIn (URL → export PDF → import).

### Exclu (phases ultérieures)
- OCR des PDF scannés, formats ODT/RTF, images.
- Scraping LinkedIn, OAuth LinkedIn.
- Lettre de motivation, éditeur drag & drop, réécriture IA du CV.
- Liens publics/expirables de CV, versioning/restauration.

## 4. Architecture

```
backend/app/modules/cv/
  __init__.py
  models.py        # Resume
  schemas.py       # ResumeContent + DTO (Pydantic v2)
  service.py       # CRUD, duplication, photo, orchestration import/export
  renderers.py     # render_pdf / render_docx
  router.py        # /api/v1/cv
backend/app/services/
  cv_import.py     # parser déterministe PDF/DOCX -> ResumeContent + warnings
backend/alembic/versions/
  0012_cv.py       # création de la table resumes

frontend/app/(dashboard)/cv/page.tsx
frontend/components/cv/
  cv-editor.tsx        # formulaire multi-sections
  cv-preview.tsx       # aperçu live (HTML/CSS aligné sur l'export)
  cv-import-dialog.tsx # import PDF/DOCX + LinkedIn
  cv-toolbar.tsx       # sélecteur CV/modèle/couleur/police, save status, export
frontend/lib/cv-templates.ts  # modèles + palettes + polices (source partagée UI)
frontend/lib/api.ts           # ajout du client CV
```

Réutilisation :
- `app/services/extraction.py::extract_blocks` pour lire PDF/DOCX ;
- `app/services/storage.py` pour photo et fichiers ;
- `reportlab` et `python-docx` (déjà en dépendances) pour l'export.

Le routeur est enregistré dans `backend/app/api/v1/router.py` avec le préfixe `/cv`.

## 5. Modèle de données

Table `resumes` :

| Colonne | Type | Notes |
|---------|------|-------|
| `id` | UUID (PK) | |
| `user_id` | UUID FK `users.id`, index | Propriétaire ; **seul critère d'accès** |
| `organization_id` | UUID FK `organizations.id`, nullable | Contexte/audit uniquement, jamais utilisé pour l'autorisation |
| `title` | String(120) | Nom du CV (ex. « CV Data ») |
| `template_key` | String(32) | `classic` \| `modern` \| `minimal` |
| `accent_color` | String(7) | Hex `#RRGGBB` |
| `font_family` | String(32) | Enum de polices sûres |
| `language` | String(5) | `fr` \| `en` (réglages d'affichage/labels) |
| `photo_storage_key` | String(255), nullable | Clé de stockage privée |
| `content` | JSONB | Contenu structuré (voir ci-dessous) |
| `status` | String(16) | `draft` \| `complete` (calculé : `complete` si `basics.first_name`, `basics.last_name`, `basics.email` présents **et** au moins une expérience ou formation) |
| `created_at`, `updated_at` | DateTime(tz) | |

Contenu (`ResumeContent`, JSONB), toutes les listes bornées et tous les textes limités :

```jsonc
{
  "basics": {
    "first_name": "", "last_name": "", "headline": "",
    "email": "", "phone": "", "address": "", "city": "", "country": "",
    "linkedin_url": "", "website": "", "birth_date": null,
    "nationality": "", "driving_license": ""
  },
  "summary": "",
  "experiences": [{
    "title": "", "company": "", "location": "",
    "start_date": "2020-01", "end_date": null, "current": true,
    "description": "", "achievements": [""]
  }],
  "education": [{
    "degree": "", "school": "", "location": "",
    "start_date": "2016-09", "end_date": "2018-06", "current": false,
    "description": ""
  }],
  "skills": [{ "name": "", "level": 3, "category": "" }],
  "languages": [{ "name": "", "level": "B2" }],
  "certifications": [{ "name": "", "issuer": "", "date": "2024-05", "url": "" }],
  "interests": [{ "name": "" }],
  "custom_sections": [{ "title": "", "items": [{ "title": "", "subtitle": "", "date": "", "description": "" }] }]
}
```

`level` compétence : entier 1–5. `level` langue : libellé libre court ou CECRL (`A1`…`C2`).
Dates au format `YYYY-MM` (chaînes) pour éviter tout problème de fuseau.

## 6. API `/api/v1/cv`

Toutes les routes exigent `get_current_user`. **Aucune** route n'utilise `require_permission` :
tout utilisateur authentifié gère uniquement ses propres CV. Toute ressource d'un autre
utilisateur renvoie `404` (pas `403`, pour ne pas divulguer l'existence).

| Méthode | Chemin | Description |
|---------|--------|-------------|
| GET | `/resumes` | Liste des CV de l'utilisateur (résumés) |
| POST | `/resumes` | Crée un CV (contenu vide initialisé avec le modèle visuel choisi) |
| GET | `/resumes/{id}` | Détail complet |
| PATCH | `/resumes/{id}` | **Auto-save** : mise à jour partielle (contenu et/ou méta) |
| DELETE | `/resumes/{id}` | Supprime le CV (+ photo) |
| POST | `/resumes/{id}/duplicate` | Duplique le CV de l'utilisateur |
| POST | `/resumes/{id}/photo` | Upload photo (multipart) |
| DELETE | `/resumes/{id}/photo` | Supprime la photo |
| GET | `/resumes/{id}/photo` | Téléchargement authentifié de la photo |
| GET | `/resumes/{id}/export?format=pdf\|docx` | Fichier généré (Content-Disposition) |
| GET | `/templates` | Catalogue des modèles/colors/fonts autorisés |
| POST | `/import` | Multipart PDF/DOCX → `{content, warnings}` **non persisté** |
| POST | `/import/linkedin` | `{url}` → `{mode:"pdf_required", instructions}` ; rejette un domaine non LinkedIn |

Règles de réponse :
- Erreurs via `AppError`/`NotFoundError` existants (format `{"error": {...}}`).
- Export renvoie `application/pdf` ou le type DOCX avec nom de fichier slugifié.
- `PATCH` renvoie l'état complet à jour (pour l'auto-save).

## 7. Import (PDF/DOCX) et LinkedIn

`services/cv_import.py::parse_resume(text_blocks) -> ImportResult` :
- Détection d'en-têtes FR/EN : EXPÉRIENCE(S)/EXPERIENCE, FORMATION/EDUCATION,
  COMPÉTENCES/SKILLS, LANGUES/LANGUAGES, CERTIFICATIONS, CENTRES D'INTÉRÊT/INTERESTS.
- Extraction : e-mail, téléphone, URL LinkedIn, dates `MM/YYYY`/`YYYY`, puces `- •`.
- Construction best-effort de `ResumeContent` + liste `warnings` (champs non détectés).
- **Déterministe, sans LLM** ; aucun OCR. PDF sans texte → `AppError` expliquant d'utiliser DOCX.

LinkedIn :
- `POST /import/linkedin` valide `host` ∈ `linkedin.com`/`www.linkedin.com` (sous-domaines inclus).
- Ne fait **aucune** requête réseau vers LinkedIn. Renvoie des instructions d'export PDF.
- L'utilisateur poursuit via `POST /import` avec le PDF exporté.

## 8. Rendu et export

`renderers.py` :
- `render_pdf(content, design) -> bytes` (reportlab) ;
- `render_docx(content, design) -> bytes` (python-docx).
- Modèles : `classic` (mono-colonne sobre ATS), `modern` (bandeau latéral, accent), `minimal`
  (épuré, sans photo par défaut). Le modèle détermine l'ordre/positionnement des sections.
- Couleurs : palette prédéfinie + hex libre validé. Polices : jeu sûr
  (`Helvetica/Arial`, `Georgia`, `Calibri`) mappé pour PDF et DOCX.
- L'aperçu frontend reproduit fidèlement la même structure ; les constantes de modèle sont
  dupliquées de façon contrôlée (backend = vérité pour l'export, frontend = rendu écran).

## 9. Frontend (page `/cv`)

- Entrée de navigation : « Mon CV » (icône contact) dans `workspaceNav`.
- Mise en page : formulaire à gauche, **aperçu live collant** à droite ; sur mobile, bascule
  Formulaire / Aperçu.
- Barre d'outils : sélecteur multi-CV, modèle, couleur, police, indicateur « Enregistré »,
  boutons Exporter PDF / DOCX, Importer.
- Sections du formulaire (répétables, réordonnables, ajout/suppression) : identité + photo,
  profil, expériences, formation, compétences, langues, certifications, centres d'intérêt,
  sections personnalisées.
- Auto-save : `PATCH` debouncé (~800 ms), statut (`saving`/`saved`/`error`), garde de
  navigation si modification non enregistrée.
- Import : dialogue d'upload → progression → **écran de revue** (avertissements + champs
  éditables) → « Utiliser ce contenu » (crée/met à jour le brouillon).
- LinkedIn : saisie d'URL → modale d'instructions → même parcours d'upload.
- Accessibilité : labels associés, navigation clavier, focus visibles, responsive.

## 10. Validation et limites

- Schémas Pydantic v2 stricts (types, longueurs, `YYYY-MM`, e-mail, URL, hex `#RRGGBB`,
  enums modèle/police/langue).
- Limites : 20 expériences, 20 formations, 50 compétences, 20 langues, 20 certifications,
  20 centres d'intérêt, 10 sections libres, 20 éléments par section libre.
- Longueurs de texte : titre ≤ 120, champs courts ≤ 255, descriptions ≤ 5 000.
- Photo : JPEG/PNG/WebP, ≤ 2 Mo ; type vérifié par signature ; dimensions minimales.
- Taille totale du contenu (JSON) ≤ 256 Ko.

## 11. Sécurité et confidentialité

- Toutes les requêtes filtrent `user_id = utilisateur courant` ; `404` si non trouvé.
- `organization_id` n'entre jamais dans l'autorisation.
- Photo servie via endpoint authentifié ; clé de stockage jamais exposée.
- Suppression : ligne DB + fichier photo (best-effort si fichier absent).
- Audit léger : `cv.create`, `cv.export`, `cv.import`, `cv.delete` — **sans contenu**.
- Aucun scraping LinkedIn ; aucune donnée CV envoyée à un tiers.

## 12. Tests

Backend (`pytest`) :
- Parser : fixtures PDF/DOCX (FR et EN), détection sections/dates/contact, warnings.
- Validation des schémas (bornes, formats, couleurs, dates).
- Renderers : PDF commence par `%PDF`, DOCX est un zip valide, nom de fichier correct.
- Isolation : l'utilisateur A ne peut ni lire/patch/delete/exporter le CV de B (404).
- Auto-save partiel, duplication, suppression + photo.
- Photo : type/taille rejetés ; téléchargement authentifié.
- LinkedIn : domaine accepté/rejeté, aucune requête réseau.

Frontend :
- `vitest` : reducers d'édition, debounce d'auto-save, sérialisation du formulaire.
- `playwright` (`e2e/cv.spec.ts`) : créer → éditer → auto-save → exporter (route mockée),
  import (route mockée) et flux LinkedIn (instructions visibles).

Manuel : parité visuelle aperçu ↔ PDF pour les 3 modèles.

## 13. Migration

- Alembic : nouvelle révision `0012_cv` (`down_revision = "0011_capabilities"`),
  création de `resumes` + index `user_id`.
- `app/db/models.py` importe `Resume` pour qu'Alembic/les mappers le voient.

## 14. Phasage

- **Phase 1** : modèle + migration + CRUD + éditeur + aperçu + export PDF/DOCX (modèle `classic`).
- **Phase 2** : modèles `modern`/`minimal` + couleur/police + photo.
- **Phase 3** : import PDF/DOCX + parcours LinkedIn + tests E2E.

## 15. Critères d'acceptation

1. Un utilisateur authentifié crée plusieurs CV, les retrouve après reconnexion.
2. L'édition déclenche un auto-save visible et persistant.
3. L'export PDF et DOCX produit un fichier valide contenant les informations saisies.
4. Un CV de l'utilisateur A n'est jamais accessible par l'utilisateur B (404).
5. L'import d'un PDF/DOCX pré-remplit un brouillon éditable avec avertissements.
6. Le champ URL LinkedIn n'effectue aucun scraping et guide vers l'export PDF.
7. La photo est privée, validée (type/taille) et supprimable.
8. `ruff`, `mypy`, `pytest`, `typecheck`, `lint` et E2E passent.

## 16. Risques et mitigations

- **Fidélité d'import PDF faible** → parser déterministe + revue éditable obligatoire ;
  message clair si PDF sans texte.
- **Divergence aperçu/export** → mêmes tokens de design documentés ; tests manuels des 3 modèles.
- **Données personnelles** → isolation `user_id`, pas de partage, audit sans contenu.
- **Attente « toutes les fonctionnalités cv.fr »** → périmètre explicite ci-dessus ; lettre de
  motivation et drag & drop renvoyés en phase ultérieure.
