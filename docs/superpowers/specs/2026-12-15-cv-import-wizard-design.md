# Design — Assistant d'import CV dédié (dépôt → extraction → correction → génération → téléchargement)

Date : 2026-12-15
Statut : approuvé par l'utilisateur (2026-12-15), en attente de relecture du spec.
Périmètre : frontend uniquement (`frontend/app/(dashboard)/cv/page.tsx`, `frontend/e2e/cv.spec.ts`). Aucun changement backend, aucun commit sans confirmation explicite.

## 1. Problème

Le flux d'import actuel effectue la sélection de fichier, puis appelle immédiatement l'extraction et la création/remplacement du CV (`runImport`, page.tsx:512). Le processus attendu est : **déposer un fichier → extraire les informations → reconnaître les rubriques → corriger les données → générer un nouveau CV → télécharger en PDF et DOCX**.

Constat sur l'existant :

- Dépôt : sélecteur de fichier uniquement (pas de glisser-déposer).
- Extraction + reconnaissance des rubriques : déjà faites côté backend (`POST /cv/import` renvoie `CvImportResult { content, warnings }`, `frontend/lib/cv-api.ts:144-147`) — invisibles pour l'utilisateur sauf warnings.
- Correction : aucune revue avant génération ; l'utilisateur corrige après coup, une fois atterri à l'étape 2 du flux guidé.
- Génération : création ou remplacement, décidée *avant* l'extraction (choix « Remplacer/Créer » affiché dès la sélection du fichier, page.tsx:734-768).
- Téléchargement : uniquement à l'étape 5 du flux guidé ; aucun enchaînement proposé après import.

## 2. Solution retenue

Transformer la carte « Importer un CV existant » (page.tsx:707-796) en assistant interne en 4 temps. Le backend ne change pas : `POST /cv/import` extrait et parse déjà ; seul le moment de la création/remplacement est différé, après une étape de correction.

| Temps | Comportement |
|---|---|
| 1. Dépôt | Zone de dépôt glisser-déposer + bouton « Choisir un fichier » ; accept `.pdf,.doc,.docx`, 20 Mo max (validation serveur inchangée) |
| 2. Extraction | Pendant l'appel : « Extraction des informations et reconnaissance des rubriques… » ; échec = erreur claire, retour au dépôt |
| 3. Correction | Champs extraits éditables (identité + accroche) et résumé des rubriques reconnues ; édition *avant* génération |
| 4. Génération + téléchargement | Création ou remplacement au clic « Générer le CV » ; panneau final proposant PDF/DOCX immédiatement et retour à l'éditeur |

Le bloc LinkedIn guidé (page.tsx:769-793) reste inchangé, en bloc secondaire sous l'assistant dans la même carte. Le parcours LinkedIn débouche toujours sur l'import de fichier PDF — qui passera désormais par l'assistant.

## 3. États de l'assistant

Nouvel état local (dans `CvPage`) :

```ts
type ImportWizardStep = "drop" | "extracting" | "review" | "done";
const [importStep, setImportStep] = useState<ImportWizardStep>("drop");
const [parsedContent, setParsedContent] = useState<ResumeContent | null>(null);
```

- `drop` : zone de dépôt active (surlignage au survol glissé).
- `extracting` : appel `importResumeFile(file)` en cours ; dépôt désactivé.
- `review` : `parsedContent` éditable affiché ; boutons Annuler / Générer.
- `done` : CV généré ; boutons de téléchargement + « Modifier dans l'éditeur ».

Réinitialisation : fermer la carte (toggle « Importer ») ou Annuler remet `importStep` à `"drop"` et `parsedContent` à `null`. Ouvrir la carte repart de `"drop"`.

## 4. Temps 1 — Dépôt

- Zone : `<div>` avec handlers `onDragOver` (`preventDefault` + état visuel `dragActive`), `onDragLeave`, `onDrop` (`preventDefault`, prend `event.dataTransfer.files?.[0]`). Même fonction d'entrée que le sélecteur : `startExtraction(file)`.
- Texte : « Déposez votre fichier ici, ou cliquez pour choisir » + rappel « PDF ou Word (.doc/.docx), 20 Mo maximum ».
- Le `<input type="file">` existant (`accept=".pdf,.doc,.docx"`, `aria-label="Fichier CV à importer"`) est conservé, déclenché par un bouton « Choisir un fichier » ; sa valeur est toujours vidée dans `onChange` (ré-sélection du même fichier possible, comportement actuel).
- Fichier absent → rien. Toute validation format/taille reste côté serveur (415/413 existants) et s'affiche via l'erreur existante.

## 5. Temps 2 — Extraction

`startExtraction(file)` remplace l'ancien découpage `handleImportFile`/`runImport` :

```ts
const startExtraction = async (file: File) => {
  clearMessages();
  setBusy(true);
  setImportStep("extracting");
  setImportWarnings([]);
  try {
    const result = await importResumeFile(file);
    setParsedContent(result.content);
    setImportWarnings(result.warnings);
    setImportStep("review");
  } catch (err) {
    setImportStep("drop");
    setError(messageFor(err, "Import impossible. Le fichier doit être un PDF ou un Word (.doc/.docx)."));
  } finally {
    setBusy(false);
  }
};
```

Affichage pendant `extracting` : spinner (icône `Loader2` existante) + texte « Extraction des informations et reconnaissance des rubriques… ».

## 6. Temps 3 — Correction (avant génération)

Contenu affiché dans la carte, quand `importStep === "review"` et `parsedContent` non nul :

- Titre : « Vérifiez les informations extraites ».
- Formulaire éditable des champs d'identité, contrôlé par `parsedContent.basics` (mêmes `Field`/`Input` que l'éditeur) : Prénom, Nom, Titre professionnel (`headline`), Email, Téléphone, Ville. Plus un champ pleine largeur « Accroche » (`summary`). Les labels réutilisent exactement ceux de l'étape 2 du flux guidé (page.tsx:1012-1050) pour ne pas inventer de nouveau vocabulaire.
- Résumé des rubriques reconnues (lecture seule), une ligne par section présente dans `parsedContent` : Expériences (n), Formation (n), Compétences (n), Langues (n), Certifications (n), Centres d'intérêt (n), Qualités (n), Sections personnalisées (n) — seules les sections non vides sont listées.
- Warnings existants (`importWarnings`) affichés en `Alert variant="warning"` « Import partiel » (composant déjà présent page.tsx:696-705, rendu dans la carte plutôt qu'au-dessus de l'éditeur pendant la revue).
- Boutons :
  - « Annuler » (ghost) → retour dépôt, `parsedContent = null`.
  - Si un CV est ouvert (`resume` non nul) : « Remplacer le CV courant » (navy) et « Créer un nouveau CV » (secondary) — le choix remplacer/créer déménage ici, il n'apparaît plus dès la sélection du fichier.
  - Sinon : « Générer le CV » (primaire).

Les corrections détaillées des rubriques (expériences, compétences…) restent possibles après génération dans l'éditeur guidé (étapes 2-3) ; cet écran pré-génération couvre l'identité et l'accroche, champs les plus sensibles aux erreurs d'extraction.

## 7. Temps 4 — Génération puis téléchargement

`generateImport(mode: "new" | "replace")` reprend la logique actuelle de `runImport` (page.tsx:518-548), avec `parsedContent` corrigé au lieu de `result.content` :

- `replace` (uniquement si `resume`) : `cvApi.update(resume.id, { content })`, resynchronise draft/summaries/`lastSavedRef`, `setStep(2)` + `storeStep(resume.id, 2)`, notice « CV importé dans le CV courant. Vérifiez et complétez les informations détectées. » (inchangée).
- `new` : `cvApi.create({ title: suggestResumeTitle(content), template_key: draft?.template_key ?? "classic", accent_color/font_family/font_size/line_spacing/language repris du draft ouvert sinon valeurs par défaut actuelles, content })`, puis `selectCreated(created)` (qui force l'étape guidée 1) surchargé comme aujourd'hui par `setStep(2)` + `storeStep(created.id, 2)`, notice « CV importé. Vérifiez et complétez les informations détectées. » (inchangée).

Après succès : `setImportStep("done")` — la carte **reste ouverte** sur le panneau final (au lieu de se fermer comme aujourd'hui) :

- Texte : « Votre CV a été généré. Vous pouvez le télécharger ou continuer à le modifier. »
- Bouton « Télécharger (PDF) » → `handleExport("pdf")` ; bouton « DOCX » → `handleExport("docx")` (mêmes libellés que l'étape 5 du flux guidé ; `resume` est défini dans les deux branches à ce stade).
- Bouton « Modifier dans l'éditeur » → ferme la carte (`setImportOpen(false)`), remet l'assistant à `"drop"`, efface `parsedContent`. L'utilisateur est déjà à l'étape 2 du flux guidé (posée par la génération).
- Erreur pendant la génération : message existant, retour à `"review"` pour réessayer.

## 8. Suppression de l'ancien comportement

- `pendingImport` et l'alerte « Un CV est ouvert » pré-extraction (page.tsx:734-768) sont supprimés ; le choix remplacer/créer n'existe plus qu'au temps 3.
- `handleImportFile` et `runImport` sont remplacés par `startExtraction` + `generateImport` (§5, §7).
- L'alerte warnings au-dessus de l'éditeur (page.tsx:696-705) : conservée pour l'après-génération (« Modifier dans l'éditeur ») ; pendant la revue, les warnings sont affichés dans la carte (§6). `importWarnings` continue d'être alimenté par l'extraction et conservé après génération comme aujourd'hui.

## 9. Tests

E2E (`frontend/e2e/cv.spec.ts`), adaptations des tests d'import existants :

- « imported CV content is shown in the preview… » : après sélection du fichier, l'assistant passe en revue — cliquer « Remplacer le CV courant » *dans l'étape de correction*, puis (panneau final) « Modifier dans l'éditeur » avant les assertions d'aperçu existantes (inchangées). Asserter aussi l'étape 2 active comme aujourd'hui.
- « import while a CV is open asks to replace or create » : renommer/réécrire en « import asks to review extracted data, then replace or create » — après dépôt : écran de revue visible (champ Prénom pré-rempli), boutons Remplacer/Créer présents ; Annuler ramène au dépôt ; re-dépôt puis « Créer un nouveau CV » → panneau final visible avec boutons de téléchargement.
- Nouveau test glisser-déposer : `setInputFiles` ne couvre pas le drop ; utiliser `page.dispatchEvent`/`DataTransfer` Playwright pour déposer le fichier sur la zone, asserter l'écran de revue.
- Nouveau test correction pré-génération : modifier le champ Prénom à l'écran de revue, générer en mode création, asserter que le payload du POST `/cv/resumes` contient le prénom corrigé (pattern `waitForRequest` existant).
- Nouveau test téléchargement final : après génération, cliquer « Télécharger (PDF) » du panneau final et asserter le nom de fichier suggéré (mock export existant).
- Tests hors import : inchangés. Gates complètes : typecheck, lint, vitest, e2e cv (11 actuels adaptés + nouveaux), rebuild Docker frontend, `/cv` en 200.

## 10. Critères d'acceptation

1. Déposer un fichier (glisser-déposer ou sélecteur) lance l'extraction avec un indicateur explicite.
2. Après extraction, l'utilisateur voit les champs d'identité extraits (éditables), le résumé des rubriques reconnues et les warnings s'il y en a — avant toute création.
3. Modifier un champ à l'écran de revue se retrouve dans le CV généré (payload POST/PATCH).
4. Avec un CV ouvert, le choix Remplacer/Créer nouveau n'apparaît qu'à la génération ; sans CV ouvert, génération directe.
5. Après génération réussie, l'assistant propose immédiatement le téléchargement PDF et DOCX ; « Modifier dans l'éditeur » ferme l'assistant et atterrit à l'étape 2 du flux guidé.
6. Annuler à l'écran de revue ne crée ni ne modifie aucun CV.
7. Parcours LinkedIn inchangé (instructions `pdf_required`, puis import du PDF via le nouvel assistant).
8. Toutes les suites passent (typecheck, lint, vitest 5/5, e2e cv) et l'app rebuildée répond en 200.

## 11. Limites connues

- L'édition pré-génération ne couvre que l'identité + l'accroche ; les rubriques détaillées se corrigent après génération dans l'éditeur guidé. Un éditeur de revue complet dupliquerait l'étape 3 — hors périmètre (YAGNI).
- Le glisser-déposer n'a pas d'équivalent clavier propre : le bouton « Choisir un fichier » reste le chemin accessible (conservé).
- `page.tsx` est déjà volumineux (~2070 lignes) ; l'assistant ajoute ~150 lignes de JSX localisé dans la carte d'import. Aucune extraction de composant n'est prévue dans ce chantier.
