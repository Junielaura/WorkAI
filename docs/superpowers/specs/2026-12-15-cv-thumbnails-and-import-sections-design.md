# Spécification — Vignettes réalistes des modèles et découpage des CV importés

- **Date** : 2026-12-15
- **Statut** : Approuvé (design validé par l'utilisateur)
- **Périmètre** : module `cv` (FastAPI + Next.js), suite de
  `2026-12-14-cv-fr-templates-design.md`

## 1. Contexte et objectif

Deux écarts avec le rendu attendu (référence : cv.fr) :

1. **Modèles peu professionnels** — la galerie affiche des vignettes abstraites
   (`TemplateThumb` : barres grises, sans texte) et non un aperçu du vrai modèle.
2. **CV importés affichés « en bloc »** — quand l'extraction PDF/DOCX ne fait pas
   apparaître de titres de sections reconnus, tout le texte est versé dans `summary` ;
   l'aperçu montre un seul bloc « Profil » au lieu des sections séparées (Profil,
   Informations personnelles, Expériences, Formation, Compétences, Langues,
   Centres d'intérêt, Qualités).

Objectif : des vignettes qui montrent le vrai rendu (contenu d'exemple réaliste) et un
parseur d'import plus robuste qui sépare les sections, sans IA ni OCR.

## 2. Décisions verrouillées

| Sujet | Décision |
|-------|----------|
| Inspiration | Reprendre les codes de présentation de cv.fr (mini-CV réalistes, sections nommées), sans copier d'assets |
| Vignettes | Vrai composant `ResumePreview` avec un contenu d'exemple partagé, réduit dans la carte |
| Import | Parseur déterministe amélioré + fallback heuristique de classement (pas de LLM) |
| Comportement sans titres | Découpage heuristique best-effort + avertissement visible |
| Source de vérité du rendu | `ResumePreview` unique (pas de duplication de layout) |

## 3. Frontend — vignettes réalistes

### 3.1 Contenu d'exemple

Nouveau fichier `frontend/lib/cv-sample.ts` exportant `SAMPLE_RESUME_CONTENT`
(type `ResumeContent`) avec des données réalistes couvrant toutes les sections :
identité + coordonnées, profil, expériences, formation, compétences, langues,
centres d'intérêt, qualités. Aucune photo (pas d'asset binaire requis).

### 3.2 Composant vignette

Nouveau `frontend/components/cv/template-thumbnail.tsx` :

- rend `<ResumePreview content={SAMPLE_RESUME_CONTENT} templateKey={...} accentColor={...}
  fontFamily={...} language="fr" />` ;
- conteneur à ratio A4 (`aspect-[210/297]`), `overflow-hidden`, aligné en haut,
  `pointer-events-none`, `select-none`, `aria-hidden` ;
- `ResumePreview` se met déjà à l'échelle selon la largeur du conteneur ; la hauteur
  excédentaire est rognée proprement (aperçu du haut de page, comme cv.fr) ;
- pas de nouvelle logique de mise en page : une seule source de vérité.

### 3.3 Galerie

Dans `frontend/app/(dashboard)/cv/page.tsx` :

- remplacer `TemplateThumb` par `TemplateThumbnail` dans le bouton de sélection ;
- conserver le nom, la pastille de couleur, l'état sélectionné et la description
  (repris de cv.fr : miniature + nom + description + action) ;
- supprimer `TemplateThumb` et `Bar` devenus inutiles.

### 3.4 Performance

- La galerie est rendue uniquement quand le panneau « Apparence » est ouvert
  (comportement actuel).
- 12 rendus réduits simultanés sont acceptés (composant statique, pas d'interaction).
- Si le coût devient perceptible, repli : rendu différé au survol ; hors périmètre initial.

## 4. Backend — découpage des sections à l'import

Fichier `backend/app/services/cv_import.py` (parseur déterministe existant).

### 4.1 Reconnaissance des titres

Renforcer `_section_key` et `_SECTION_ALIASES` :

- normalisation : replier les accents, minuscules, espaces internes, `&` → `et` ;
- tolérer les titres à lettres espacées (`C O M P É T E N C E S` → `competences`) ;
- ignorer la ponctuation finale et les puces/numéros de tête ;
- ajouter des alias courants : `formation et certifications`, `formations et diplômes`,
  `vie professionnelle`, `expériences pro`, `savoir-être`/`soft skills`,
  `compétences informatiques`/`outils et technologies`, `langues et niveaux`,
  `coordonnées`/`contact`/`état civil` (pseudo-section `basics`, exclue du Profil) ;
- garder la reconnaissance « alias : contenu » sur une même ligne.

### 4.2 Fin du « tout dans Profil »

- Les lignes hors section ne sont plus concaténées indistinctement dans `summary`.
- Si au moins une section est reconnue, les lignes d'en-tête servent à l'identité ;
  le `summary` ne reçoit que le contenu réellement rattaché au Profil.
- Si **aucune** section n'est reconnue, déclencher le classement heuristique.

### 4.3 Fallback heuristique `_infer_sections`

Classement déterministe des lignes hors section :

- **education** : mots-clés de diplômes/établissements (`Master`, `Licence`, `BTS`,
  `DUT`, `Bac`, `Doctorat`, `MBA`, `diplôme`, `ingénieur`, `école`, `université`),
  avec dates associées ;
- **experiences** : lignes avec plage de dates (`2019 - 2021`, `sept. 2019 - Aujourd'hui`)
  et intitulé/société, puces rattachées ;
- **skills** : listes séparées par virgules/points-virgules ou technos connues ;
- **languages** : noms de langues + niveau (`A1`–`C2`, `courant`, `bilingue`, …) ;
- **basics** : coordonnées/meta (email, téléphone, URL, `Né`, `Permis`, `Nationalité`,
  adresse) — consommées par les champs existants ;
- **summary** : le reste.

Garde-fous : ne pas inventer d'entrées sans indice ; limiter aux motifs fiables ;
conserver les tests existants verts.

### 4.4 Avertissements

Ajouter un avertissement explicite lorsque le classement heuristique est utilisé
(« Sections non détectées : structuration automatique approximative. Vérifiez le contenu. »)
et conserver les avertissements existants (nom, e-mail, contenu vide).

## 5. Fichiers touchés

Frontend :

- `frontend/lib/cv-sample.ts` (nouveau)
- `frontend/components/cv/template-thumbnail.tsx` (nouveau)
- `frontend/app/(dashboard)/cv/page.tsx` (remplacement des vignettes)

Backend :

- `backend/app/services/cv_import.py` (normalisation, alias, fallback, warnings)
- `backend/tests/test_cv_import.py` (nouveaux cas)

## 6. Tests et critères d'acceptation

Backend (`pytest`) :

- CV sans aucun titre de section → expériences, formation, compétences et langues
  séparées (plus de bloc unique dans `summary`).
- Titre `FORMATION ET CERTIFICATIONS` reconnu comme section.
- Titre espacé `C O M P É T E N C E S` reconnu.
- Alias ajoutés (`savoir-être`, `outils et technologies`, `coordonnées`) reconnus.
- Tests existants de `test_cv_import.py` toujours verts.
- Avertissement heuristique présent quand aucun titre n'est détecté.

Frontend :

- La galerie affiche 12 mini-CV réalistes (texte lisible, sections visibles),
  et non des barres grises.
- Choisir un modèle met à jour l'aperçu principal (comportement inchangé).
- `npm run lint` et vérification TypeScript sans erreur.

## 7. Hors périmètre

- Copie pixel-perfect des visuels cv.fr et de leurs assets.
- Import par LLM ou OCR.
- Conservation de la mise en page du fichier importé.
