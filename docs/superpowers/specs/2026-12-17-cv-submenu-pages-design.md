# Sous-menus « Mon CV » fonctionnels — Design

Date : 2026-12-17
Statut : validé par l'utilisateur (brainstorming), en attente de revue de la spec

## Contexte

Le menu latéral (`frontend/lib/nav.ts`) déclare sous « Mon CV » 10 entrées. Seules
`/cv` et `/cv/linkedin/callback` existent : les 9 autres routes renvoient une 404
(`/cv/analysis`, `/cv/job-match`, `/cv/suggestions`, `/cv/history`, `/cv/share`,
`/cv/comments`, `/cv/collaborators`, `/cv/import`, `/cv/linkedin`). Par ailleurs,
`NavSection` (`frontend/components/layout/app-shell.tsx`) stocke l'ouverture des
sous-menus dans un `useRef` muté sans `setState`, donc le sous-menu ne s'affiche pas
de façon fiable.

Les fonctionnalités correspondantes existent déjà, mais uniquement sous forme de
panneaux à l'intérieur de la page `/cv` (étape « IA & Offre », carte « Importer »,
`SharePanel`, `HistoryPanel`, `CommentsPanel`) et d'endpoints backend `/api/v1/cv/*`.

## Objectif

Créer les 9 pages réelles sous `/cv/*`, chacune présentant le panneau correspondant
avec un vrai routage, sans modifier l'interface de création et d'importation du CV
dans `/cv` (le rendu de `/cv` doit rester identique).

## Hors périmètre

- Refonte visuelle de l'éditeur `/cv` (pas de passage en interface type cv.fr).
- Nouveaux endpoints backend : tous les endpoints nécessaires existent déjà.
- Modification du comportement de l'éditeur ou de l'interface d'import de `/cv`
  (hors changement non visuel de sélection du CV courant, décrit ci-dessous).

## Décisions validées

1. Créer 9 vraies pages (`page.tsx`) plutôt que des ancres, des redirections ou la
   suppression des sous-menus.
2. Sélection du CV : dernier CV édité + sélecteur en haut de page
   (`?resume=` → `localStorage["cv-last-resume"]` → CV le plus récent).
3. Import et LinkedIn : extraire l'UI existante de `/cv` en composants partagés,
   réutilisés à l'identique par `/cv` et par les nouvelles pages.
4. Partage et collaborateurs : découper `SharePanel` en deux sous-panneaux
   (`PublicSharePanel`, `CollaboratorsPanel`) ; `SharePanel` les recompose à
   l'identique dans `/cv`.
5. Analyse ATS / Matching Offre / Suggestions IA ont trois rôles distincts.
6. Architecture : hook `useCvWorkspace()` + composant d'en-tête partagé, sans
   layout Next imposé à `/cv`.

## Architecture et composants

### Nouveaux modules

- `frontend/lib/cv-workspace.ts` : fonctions pures testables
  - `resolveCvResumeId(resumes, queryId, storedId)` : `queryId` s'il correspond à un
    CV de la liste, sinon `storedId` s'il correspond, sinon le premier CV de la
    liste, sinon `null`.
  - `buildCommentSectionOptions(content)` : sections standard (`CV_SECTION_KEYS` +
    `cvLabels`) et sections personnalisées du CV.
- `frontend/lib/use-cv-workspace.ts`
  - `useCvWorkspace()` : charge `cvApi.list()`, résout le CV sélectionné avec
    `resolveCvResumeId`, persiste l'id dans `localStorage["cv-last-resume"]`, expose
    `{ resumes, loading, error, selectedId, selectResume, reload }`.
- `frontend/components/cv/workspace-header.tsx`
  - `CvWorkspaceHeader` : titre de la page, `<select>` des CV, bouton
    « Ouvrir dans l'éditeur » vers `/cv?resume=<selectedId>`, zone notice/erreur.
- `frontend/components/cv/public-share-panel.tsx` : `PublicSharePanel` (lien public).
- `frontend/components/cv/collaborators-panel.tsx` : `CollaboratorsPanel`.
- `frontend/components/cv/import-panel.tsx` : `CvImportWizard` (assistant d'import
  complet) et `LinkedInImportPanel` (section LinkedIn), extraits de `/cv`.
- `frontend/components/cv/analysis-result-view.tsx` : `AnalysisResultView`, la vue
  résultat extraite de `JobAnalysisPanel` (même balisage), pour être réutilisée par
  l'Analyse ATS et le Matching Offre.

### Composants existants adaptés (rendu inchangé dans `/cv`)

- `frontend/components/cv/job-analysis-panel.tsx` : utilise `AnalysisResultView` en
  interne ; l'UI rendue dans `/cv` reste identique.
- `frontend/components/cv/share-panel.tsx` : recompose `PublicSharePanel` et
  `CollaboratorsPanel` ; l'UI rendue dans `/cv` reste identique.
- `frontend/app/(dashboard)/cv/page.tsx` : remplace le JSX inline de la carte Import
  et de la section LinkedIn par `CvImportWizard` / `LinkedInImportPanel` (même
  balisage, mêmes `data-testid`), et lit `?resume=` / `cv-last-resume` au chargement
  pour ouvrir le CV demandé (aucun changement visuel).
- `frontend/components/layout/app-shell.tsx` : `NavSection` passe l'état d'ouverture
  des sous-menus dans `useState` ; le sous-menu devient réellement visible et
  cliquable (`pointer-events`, `visibility`/opacité), avec attributs ARIA
  (`aria-expanded`, `aria-controls`).

### Les 9 pages (`frontend/app/(dashboard)/cv/<outil>/page.tsx`)

Chaque page est un composant client qui utilise `useCvWorkspace`, affiche
`CvWorkspaceHeader`, puis le panneau correspondant. Si aucun CV n'existe : état vide
« Aucun CV » avec lien vers `/cv`.

| Route | Page | Contenu |
|---|---|---|
| `/cv/analysis` | Analyse ATS | `cvApi.analyze({ content, language })` sans offre ; score ATS, contrôles, audit, correctifs prioritaires ; bouton « Relancer l'analyse » |
| `/cv/job-match` | Matching Offre | `JobAnalysisPanel` avec « Offre cible » pré-rempli depuis `resume.job_description` ; analyse + PATCH `job_description` ; « Ajouter les mots-clés manquants » → PATCH compétences |
| `/cv/suggestions` | Suggestions IA | « Réécrire avec l'IA » (`cvApi.rewrite`, `RewriteModal` ; appliquer crée une version « Avant réécriture » puis PATCH contenu) ; « Suggérer un profil » (`cvApi.suggestAi` kind `summary`, `SuggestionDiffModal`) |
| `/cv/history` | Historique | `HistoryPanel` ; restaurer/supprimer via les endpoints existants puis rechargement du CV |
| `/cv/share` | Partage public | `PublicSharePanel` : activer/désactiver, copier/ouvrir `/cv/public/<token>` |
| `/cv/comments` | Commentaires | `CommentsPanel` avec les sections du CV (clés `CV_SECTION_KEYS`, libellés `cvLabels`, sections personnalisées incluses) |
| `/cv/collaborators` | Collaborateurs | `CollaboratorsPanel` : liste, ajout email + rôle, retrait |
| `/cv/import` | Import OCR | `CvImportWizard` complet (dropzone PDF/DOCX/image, revue, « Créer un CV » ou « Remplacer le CV courant »), puis redirection vers `/cv?resume=<id>` |
| `/cv/linkedin` | LinkedIn | `LinkedInImportPanel` (import par URL de profil + bouton OAuth), même rendu que dans la carte Import |

## Flux de données

- Chaque page charge la liste des CV puis, si `selectedId`, `cvApi.get(selectedId)`
  pour disposer du contenu courant.
- Le sélecteur de `CvWorkspaceHeader` met à jour `selectedId`
  (`?resume=` et `localStorage`) et déclenche le rechargement du panneau.
- Les mutations (PATCH `job_description`, compétences, contenu réécrit, versions,
  partage, commentaires, collaborateurs) passent par `cvApi` et mettent à jour
  l'état local ou rechargent les données.
- `/cv` mémorise l'id du CV courant dans `localStorage["cv-last-resume"]` et accepte
  `?resume=<id>` pour ouvrir directement un CV donné.

## Gestion des erreurs et états

- Chargement : indicateur pendant `cvApi.list()` / `cvApi.get()`.
- Aucun CV : état vide avec lien vers `/cv`.
- Erreurs : messages français via `ApiError.message`, affichés dans l'en-tête ou le
  panneau (mêmes formulations que les panneaux existants).
- Actions asynchrones : boutons désactivés pendant l'appel ; succès signalé par une
  notice (ex. « Version créée », « Partage activé »).
- Aucune erreur non gérée : chaque appel est dans un `try/catch` avec état d'erreur.

## Tests

- **Unitaires (Vitest)** : `resolveCvResumeId` (priorités et ids invalides),
  `buildCommentSectionOptions` (sections standard + personnalisées). Les 35 tests CV
  existants restent verts.
- **E2E (Playwright)** : `frontend/e2e/cv-tools.spec.ts` — ouverture du sous-menu
  « Mon CV », navigation vers chacune des 9 routes sans 404, rendu du panneau
  attendu, changement de CV via le sélecteur, état vide sans CV ; mocks API sur le
  modèle de `frontend/e2e/cv.spec.ts`. Les specs CV et cover-letters existantes
  restent vertes.
- **Backend** : aucun changement d'API ; suites existantes inchangées (sous-ensemble
  CV déjà vérifié vert : 23 tests).

## Documentation

- Mettre à jour la section « Mon CV » de `docs/USER_GUIDE.md` pour lister les 9
  sous-pages et leur rôle.
- Pas de changement de `docs/API.md` (aucun endpoint modifié).
