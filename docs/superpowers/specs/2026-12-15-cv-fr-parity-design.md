# Parité cv.fr — import PDF/Word et choix remplacer/créer

Date : 2026-12-15
Statut : approuvé pour planification
Périmètre : amélioration de l'import de CV existant

## 1. Contexte et objectif

L'application permet déjà de créer, importer (PDF/DOCX) et exporter (PDF/DOCX) des CV, et
propose un parcours guidé LinkedIn. L'objectif est d'aligner l'import sur le comportement
observable de cv.fr (« Importer un CV ») sans perdre les fonctions supplémentaires déjà
présentes.

Décisions utilisateur :
- Parité fonctionnelle avec cv.fr, en conservant nos bonus (export DOCX, aide LinkedIn guidée).
- Format Word legacy `.doc` pris en charge via `antiword`.
- Quand un CV est déjà ouvert, demander à l'utilisateur s'il veut remplacer le CV courant ou
  créer un nouveau CV.

## 2. Portée

Inclus :
- Accepter `.pdf`, `.doc` et `.docx` à l'import.
- Choix explicite « Remplacer le CV courant » / « Créer un nouveau CV » lorsqu'un CV est ouvert.
- Extraction du texte des fichiers `.doc` (Word 97-2003).
- Mise à jour des libellés et messages d'erreur de l'interface d'import.

Non inclus :
- OCR supplémentaire ou LLM : le comportement d'extraction existant est conservé.
- Import par URL LinkedIn (reste un parcours guidé PDF).
- Conversion `.doc` → `.docx` par LibreOffice.
- Modification de l'export (DOCX conservé).
- Refonte du parseur de sections.

## 3. Comportement d'import

### 3.1 Sans CV ouvert
Le fichier est importé immédiatement et crée un nouveau CV (comportement actuel) : contenu
parsé, titre suggéré, apparence du brouillon courant (ou valeurs par défaut), avertissements
affichés.

### 3.2 Avec un CV ouvert
Après sélection du fichier, aucun appel réseau n'est effectué. Un encart inline demande :

- « Remplacer le CV courant » : le fichier est parsé puis `PATCH /cv/resumes/{id}` avec le
  nouveau `content`. Le titre, le modèle, la couleur, la police, la taille et l'interligne du
  CV courant sont conservés (cv.fr conserve le modèle choisi). Les avertissements sont affichés.
- « Créer un nouveau CV » : exécute le flux 3.1.
- « Annuler » : efface la sélection de fichier, ne fait rien.

Le choix est matérialisé par un état `pendingImport: { file: File } | null`. L'encart
disparaît après le choix ou l'annulation.

### 3.3 Formats et messages
- `accept=".pdf,.doc,.docx"`.
- Libellés : « Depuis un fichier PDF ou Word (.doc/.docx) », description « PDF ou Word
  (.doc/.docx) ».
- Message d'erreur d'import : « Import impossible. Le fichier doit être un PDF ou un Word
  (.doc/.docx). »
- Suppression de la mention trompeuse « sans OCR ».

## 4. Backend — extraction `.doc`

`app/services/extraction.py` :
- Nouvelle `_extract_doc(path)` :
  - localise `antiword` avec `shutil.which` ;
  - exécute `antiword -m UTF-8.txt <path>` via `subprocess.run` (capture, texte, timeout 20 s) ;
  - si le binaire est absent, le code de retour non nul, ou la sortie vide, lève
    `UnsupportedMediaTypeError` avec un message invitant à réenregistrer en `.docx` ou PDF ;
  - retourne un unique `ExtractedBlock(text=<sortie>, locator="doc")`.
- Enregistrement de `".doc": _extract_doc` dans `_EXTRACTORS`.

`app/modules/cv/router.py` :
- `IMPORT_EXTENSIONS = {".pdf", ".doc", ".docx"}`. Le message de format non pris en charge
  reste généré à partir de cet ensemble.

`backend/Dockerfile` :
- Ajout du paquet apt `antiword` à l'installation existante.

Aucune dépendance Python supplémentaire.

## 5. Frontend — détails

Fichier principal : `frontend/app/(dashboard)/cv/page.tsx`.

- Extraire le traitement actuel de `handleImportFile` dans une fonction
  `runImport(file, mode: "new" | "replace")`.
- `handleImportFile(file)` :
  - si `draft`/`resume` existe → `setPendingImport({ file })` ;
  - sinon → `void runImport(file, "new")`.
- `runImport` :
  - `importResumeFile(file)` ;
  - mode `new` : `cvApi.create(...)` puis `selectCreated(created)` (existant) ;
  - mode `replace` : `cvApi.update(resume.id, { content: result.content })`, puis mettre à
    jour `resume`, `draft` (via `toDraft(updated)`), `lastSavedRef`, `summaries`, `saveState` ;
  - afficher `setImportWarnings(result.warnings)`, fermer l'encart, `setNotice(...)`.
- Encart de choix rendu dans la carte d'import, avec `Alert` (info) et trois `Button`.
- Réinitialiser `pendingImport` à la fermeture de l'import et après succès/erreur.

## 6. Gestion des erreurs

- `.doc` illisible ou `antiword` indisponible → 415 avec message explicite, affiché tel quel
  par l'UI (via `messageFor`).
- Échec de parsing/réseau → message existant mis à jour avec les nouveaux formats.
- Un import « remplacer » ne doit pas laisser le brouillon dans un état incohérent : en cas
  d'échec, le CV courant reste inchangé.

## 7. Tests et critères d'acceptation

Tests backend :
- `_extract_doc` appelle la bonne commande et assemble le texte (mock de `shutil.which` et
  `subprocess.run`).
- `_extract_doc` lève une erreur claire si le binaire est absent ou si la sortie est vide.
- `.doc` fait partie des extensions acceptées.
- Non-régression : `pytest tests/test_cv_import.py` (et suite backend pertinente) + `ruff`.

Tests frontend :
- `npm run typecheck`, `npm run lint`, `npm run test`.
- `npm run test:e2e -- e2e/cv.spec.ts` (8 tests) reste vert.
- Vérification manuelle dans Docker après rebuild.

Critères d'acceptation :
1. Le sélecteur de fichier accepte `.pdf`, `.doc` et `.docx`.
2. Sans CV ouvert, l'import crée un nouveau CV.
3. Avec un CV ouvert, l'utilisateur voit le choix remplacer/créer/annuler.
4. « Remplacer » met à jour le contenu du CV courant en conservant son apparence et son titre.
5. Un `.doc` réel s'importe dans l'environnement Docker.
6. L'export DOCX et l'aide LinkedIn guidée fonctionnent toujours.

## 8. Risques et limites

- `antiword` ne restitue pas la mise en page ni les tableaux fins ; le parseur de sections
  reste approximatif sur les CV sans titres (avertissement existant).
- Certains `.doc` protégés ou corrompus échoueront avec un message clair.
- Ajout d'un paquet système à l'image backend (impact taille négligeable).
- Le remplacement écrase le contenu du CV courant : choix explicite de l'utilisateur, sans
  confirmation supplémentaire.
