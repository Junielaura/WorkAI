# Design — Flux de création CV guidé en 5 étapes

Date : 2026-12-15
Statut : approuvé par l'utilisateur (2026-12-15), en attente de relecture du spec.
Périmètre : frontend uniquement (`frontend/app/(dashboard)/cv/page.tsx`, `frontend/e2e/cv.spec.ts`). Aucun changement backend, aucun commit sans confirmation explicite.

## 1. Problème

Aujourd'hui, la création d'un CV se fait dans un éditeur libre en une longue page : modèle (« Apparence »), informations personnelles, profil, expériences, formation, compétences, langues, certifications, centres d'intérêt, qualités, sections personnalisées — tout est visible et modifiable en permanence, aperçu à droite, boutons d'export PDF/DOCX toujours visibles en haut.

L'utilisateur attend le processus ordonné : **choisir un modèle → remplir les champs → ajouter les expériences → personnaliser le design → télécharger (PDF et DOCX)**. Toutes les pièces existent déjà ; il s'agit de les réorganiser en parcours guidé, sans toucher à la logique métier (autosave, import, export, aperçu).

## 2. Solution retenue

Assistant guidé en 5 étapes dans la même page `/cv` (pas de nouvelle route, pas de nouvel état serveur) :

| Étape | Libellé | Contenu (panneaux existants déplacés tels quels) |
|---|---|---|
| 1 | Modèle | Galerie des modèles extraite du panneau « Apparence » (boutons modèle + `TemplateThumbnail`) |
| 2 | Informations | « Informations personnelles » + « Profil » |
| 3 | Expériences | « Expériences », « Formation », « Compétences », « Langues », « Certifications », « Centres d'intérêt », « Qualités », « Sections personnalisées » |
| 4 | Design | Reste du panneau « Apparence » : couleur d'accent, police (+ taille/interligne existants), photo |
| 5 | Télécharger | Récapitulatif (titre, statut brouillon/complet, sections remplies) + boutons « Télécharger » (PDF) et « DOCX » |

Contraintes de conception :

- L'aperçu en direct (colonne droite, `ResumePreview`) reste toujours visible, toutes étapes confondues.
- La carte « Nom du CV » + état de sauvegarde reste affichée en tête de la colonne éditeur à toutes les étapes (titre et autosave restent accessibles en permanence).
- Les boutons d'export du header (PDF « Télécharger » et « DOCX », lignes ~632-639) sont **retirés** : l'export se fait uniquement à l'étape 5.
- Le changement de modèle reste possible hors étape 1 via le stepper (retour à l'étape 1) ; l'étape 4 ne contient pas de sélecteur de modèle.

## 3. Navigation

- Nouveau composant stepper inline dans `cv/page.tsx` : 5 boutons numérotés/libellés (« 1. Modèle », « 2. Informations », « 3. Expériences », « 4. Design », « 5. Télécharger »), `aria-current="step"` sur l'étape active, clic libre vers n'importe quelle étape.
- Boutons « Retour » / « Suivant » en pied d'étape (Suivant masqué/désactivé à l'étape 5, Retour masqué à l'étape 1).
- **Aucune validation bloquante** : on peut avancer avec des champs vides (l'autosave existant gère déjà les brouillons). Il n'y a pas de notion de « champ requis » introduite par ce changement.
- Seul le panneau de l'étape active est rendu (rendu conditionnel) ; les autres panneaux ne sont pas montés. Conséquence : les tests e2e existants qui cherchent des champs hors étape doivent naviguer via le stepper.

## 4. État d'étape : où atterrit-on ?

Variable d'état `step` (1..5), persistée en `localStorage` sous une clé par CV : `cv-step:<resumeId>`.

- **Nouveau CV** (`createResume`, `duplicateResume` via `selectCreated`) → étape 1 (Modèle). Le message actuel « Commencez par renseigner vos informations » est adapté en conséquence (« Choisissez un modèle pour commencer » ou équivalent).
- **CV existant rouvert** (`openResume`, chargement initial) → étape mémorisée `cv-step:<id>` si présente et valide (1..5), sinon étape 2 (Informations) — un CV rouvert reprend là où l'utilisateur s'était arrêté, à défaut on repart des informations plutôt que du choix de modèle déjà fait.
- **Import réussi** (fichier `.pdf/.doc/.docx` en modes replace/create, et parcours LinkedIn guidé inchangé) → étape 2 (Informations), pour relire/corriger les champs pré-remplis. La mémorisation `cv-step:<id>` est mise à jour en conséquence.
- **Changement d'étape** (stepper ou Suivant/Retour) → sauvegarde immédiate de `cv-step:<resumeId>` si un CV est sélectionné.
- **Suppression du CV** : la clé `cv-step:<id>` du CV supprimé peut rester orpheline dans localStorage (inoffensif) ; nettoyage optionnel, pas exigé.

## 5. Cas inchangés (hors périmètre)

- Autosave (debounce 800 ms), statuts brouillon/complet, compteur « sections remplies » : inchangés.
- Import fichier (`.pdf/.doc/.docx`, choix remplacer/créer quand un CV est ouvert) et guidance LinkedIn : inchangés, sauf l'atterrissage à l'étape 2 après succès.
- Export PDF/DOCX : mêmes appels (`handleExport("pdf" | "docx")`, `exportResumeBlob`), seuls les boutons déménagent à l'étape 5.
- Backend, modèle de données, miniatures de modèles : inchangés.

## 6. Tests

- **e2e (`frontend/e2e/cv.spec.ts`)** :
  - Mettre à jour les tests existants qui supposent la page unique : navigation via le stepper (ex. cliquer « 3. Expériences » pour atteindre « Ajouter une expérience », étape 5 pour les boutons d'export).
  - Ajouter un parcours complet : créer un CV → étape 1 (choisir un modèle) → Suivant → étape 2 (remplir nom) → Suivant → étape 3 (ajouter une expérience) → Suivant → étape 4 (changer la couleur) → Suivant → étape 5 (télécharger PDF puis DOCX, mocks existants).
  - Test de reprise : changer d'étape, recharger/rouvrir le CV, vérifier que l'étape mémorisée est restaurée.
  - Test import : après un import réussi, l'étape 2 est active.
- **Unitaires/vitest** : inchangés (aucune logique nouvelle hors navigation), doivent rester verts.
- **Gates** : `npm run typecheck`, `npm run lint`, `npm run test`, `npm run test:e2e -- e2e/cv.spec.ts`, puis rebuild Docker frontend et contrôle HTTP 200 sur `/cv` (comme pour les chantiers précédents).

## 7. Critères d'acceptation

1. Un nouvel utilisateur qui clique « Nouveau CV » arrive sur l'étape « Modèle » et voit la galerie des modèles.
2. Le parcours Suivant traverse Informations → Expériences → Design → Télécharger dans cet ordre ; Retour et le stepper permettent de revenir/modifier à tout moment.
3. L'aperçu se met à jour en direct à chaque étape.
4. À l'étape 5, les boutons PDF et DOCX téléchargent le CV ; aucun bouton d'export n'est visible aux étapes 1-4 ni dans le header.
5. Un CV rouvert reprend l'étape où l'utilisateur s'était arrêté (défaut : Informations).
6. Après un import réussi, l'utilisateur atterrit sur « Informations ».
7. Toutes les suites (typecheck, lint, vitest, e2e cv) passent et l'app rebuildée répond en 200.

## 8. Risques / limites connues

- `page.tsx` est déjà volumineux (~1950 lignes) ; ce changement déplace des blocs JSX existants sans en créer de nouveaux substantiels. Le stepper est un petit composant local au fichier. Aucune extraction de sous-composants n'est prévue dans ce chantier (YAGNI) — à reconsidérer si le fichier grossit encore.
- Le rendu conditionnel par étape signifie que des états locaux internes aux panneaux (focus, brouillons de saisie non committés dans le `draft`) sont perdus au changement d'étape ; les champs étant contrôlés par `draft`/`content`, aucune donnée n'est perdue.
- Les e2e existants référencent des libellés de boutons d'export/partout dans la page ; leur adaptation fait partie du chantier.
