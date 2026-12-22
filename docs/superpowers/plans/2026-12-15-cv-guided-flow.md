# Flux CV guidé en 5 étapes — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transformer l'éditeur CV libre en assistant guidé en 5 étapes — Modèle → Informations → Expériences → Design → Télécharger (PDF/DOCX) — aperçu live conservé, autosave/import/export inchangés.

**Architecture:** Aucune nouvelle route ni nouvel état serveur. Dans `frontend/app/(dashboard)/cv/page.tsx`, un état local `step` (1..5) persiste par CV dans `localStorage` (`cv-step:<resumeId>`) ; le stepper et les boutons Retour/Suivant pilotent le rendu conditionnel des panneaux existants déplacés tels quels. L'export déménage du header vers l'étape 5.

**Tech Stack:** Next.js (App Router), React, TypeScript, Playwright (e2e), Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-guided-flow-design.md`

## Global Constraints

- Interface en français ; libellés d'étapes exacts : « Modèle », « Informations », « Expériences », « Design », « Télécharger ».
- Aucune validation bloquante entre étapes ; autosave (800 ms) et aperçu en direct inchangés.
- Aucun changement backend ; seuls fichiers touchés : `frontend/app/(dashboard)/cv/page.tsx` et `frontend/e2e/cv.spec.ts`.
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée par décision utilisateur permanente : WorkAI est intentionnellement non suivi par git). Ne pas lancer `git add`/`git commit`.

---

### Task 1: Assistant guidé dans `cv/page.tsx` (état, stepper, déplacement des panneaux, étape Télécharger)

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx` (fichier unique, ~1952 lignes)

**Interfaces:**
- Consumes: panneaux et handlers existants — `Panel`, `Field`, `handleExport(format: "pdf" | "docx")`, `filled` (déjà calculé ligne ~599), `draft`, `resume`, `busy`, `templates` (ligne ~600), `cn`, icônes `Download`/`FileDown`/`Check` déjà importées.
- Produces: `CV_STEPS`, type `CvStep`, `stepStorageKey`, `readStoredStep`, `storeStep`, état `step`, `goToStep(next: CvStep)` — utilisés par Task 2 (e2e via les libellés « 1. Modèle » … « 5. Télécharger », « Suivant », `aria-current="step"`).

Repères actuels dans le fichier (lignes au moment de l'écriture ; si elles ont bougé, retrouver par les titres de panneaux) :
- Header boutons export : lignes ~632-639.
- Carte titre + sauvegarde : ~845-882 (reste visible à toutes les étapes, ne pas déplacer).
- Panneau « Apparence » : 884-1111 — grille des modèles 885-933, champs design (couleur/police/langue/taille/interligne) 935-1057, photo 1059-1110.
- « Informations personnelles » : ~1113-1213. « Profil » : ~1214-1229.
- « Expériences » : ~1230-1340. « Formation » : ~1341-1474. « Compétences » : ~1475-1547. « Langues » : ~1548-1604. « Certifications » : ~1605-1689. « Centres d'intérêt » : ~1690-1729. « Qualités » : ~1730-1772. « Sections personnalisées » : ~1773-1913 (dans un `<div className="space-y-4">` fermé ~1914).

- [ ] **Step 1: Ajouter les constantes et helpers d'étape (module level)**

Juste avant `export default function CvPage() {` (ligne ~274), ajouter :

```tsx
const CV_STEPS = [
  { key: 1, label: "Modèle" },
  { key: 2, label: "Informations" },
  { key: 3, label: "Expériences" },
  { key: 4, label: "Design" },
  { key: 5, label: "Télécharger" },
] as const;

type CvStep = (typeof CV_STEPS)[number]["key"];

function stepStorageKey(resumeId: string) {
  return `cv-step:${resumeId}`;
}

function readStoredStep(resumeId: string): CvStep {
  try {
    const value = Number(window.localStorage.getItem(stepStorageKey(resumeId)));
    return (CV_STEPS.some((s) => s.key === value) ? value : 2) as CvStep;
  } catch {
    return 2;
  }
}

function storeStep(resumeId: string, step: CvStep) {
  try {
    window.localStorage.setItem(stepStorageKey(resumeId), String(step));
  } catch {
    // Stockage indisponible : l'étape reste en mémoire seulement.
  }
}
```

- [ ] **Step 2: Ajouter l'état `step` et `goToStep` dans le composant**

Dans le bloc d'états (~286-290), après `pendingImport` :

```tsx
const [step, setStep] = useState<CvStep>(2);
```

Après les refs (~295), ajouter :

```tsx
const goToStep = useCallback(
  (next: CvStep) => {
    setStep(next);
    if (selectedId) storeStep(selectedId, next);
  },
  [selectedId],
);
```

- [ ] **Step 3: Règles d'atterrissage**

a) Dans `selectCreated` (création/duplication, ~383-392), après `setSaveState("saved");` :

```tsx
setStep(1);
storeStep(created.id, 1);
```

b) Dans `createResume` (~400), remplacer le texte de notice par :

```tsx
setNotice("Nouveau CV créé. Choisissez un modèle pour commencer.");
```

c) Dans `openResume` (~307-309), après `setDraft(nextDraft);` :

```tsx
setStep(readStoredStep(id));
```

d) Dans `runImport`, branche `replace` (~482-484), après `setDraft(nextDraft);` :

```tsx
setStep(2);
if (resume) storeStep(resume.id, 2);
```

e) Dans `runImport`, branche `new` (~499), après `selectCreated(created);` (qui met l'étape à 1, on surcharge) :

```tsx
setStep(2);
storeStep(created.id, 2);
```

f) Dans `handleLinkedIn` (~532), après `setLinkedinTips(result.instructions);` :

```tsx
if (resume) {
  setStep(2);
  storeStep(resume.id, 2);
}
```

(Le parcours LinkedIn actuel ne crée aucun CV — il affiche les instructions d'export PDF — donc cette ligne ne change l'étape que si un CV est déjà ouvert.)

- [ ] **Step 4: Retirer les boutons d'export du header**

Supprimer les deux `<Button>` des lignes ~632-639 (« Télécharger » PDF et « DOCX »). Conserver « Importer » et « Nouveau CV ».

- [ ] **Step 5: Insérer le stepper après la carte titre**

Juste après la carte « Nom du CV » (se ferme ~882) et avant le premier `Panel`, insérer :

```tsx
<Card className="p-4">
  <ol className="flex flex-wrap items-center gap-2" aria-label="Étapes de création du CV">
    {CV_STEPS.map((s) => (
      <li key={s.key}>
        <button
          type="button"
          onClick={() => goToStep(s.key)}
          aria-current={step === s.key ? "step" : undefined}
          aria-pressed={step === s.key}
          className={cn(
            "rounded-full border px-3 py-1.5 text-sm font-medium transition-colors",
            step === s.key
              ? "border-blue bg-blue text-white"
              : "border-border hover:bg-background",
          )}
        >
          {s.key}. {s.label}
        </button>
      </li>
    ))}
  </ol>
</Card>
```

- [ ] **Step 6: Déplacer le panneau « Apparence » en deux panneaux d'étapes**

Remplacer l'ouverture du panneau (~884) et sa structure ainsi :

- Étape 1 — grille des modèles (lignes actuelles 885-933, JSX inchangé) dans :

```tsx
{step === 1 ? (
  <Panel title="Modèle" description="Choisissez un modèle, puis cliquez sur Suivant.">
    {/* grille CV_FAMILIES existante, JSX inchangé */}
  </Panel>
) : null}
```

- Étape 4 — champs design (lignes actuelles 935-1110 : grille couleur/police/langue/taille/interligne + bloc photo, JSX inchangé) dans :

```tsx
{step === 4 ? (
  <Panel title="Design" description="Couleur, police et photo.">
    {/* champs existants, JSX inchangé */}
  </Panel>
) : null}
```

L'ancien `<Panel title="Apparence" ...>` disparaît ; aucun autre changement au JSX déplacé.

- [ ] **Step 7: Regrouper les panneaux Contenu/Informations par étape**

Envelopper les blocs existants (JSX inchangé, seuls les wrappers changent) :

```tsx
{step === 2 ? (
  <>
    {/* Panneau « Informations personnelles » existant */}
    {/* Panneau « Profil » existant */}
  </>
) : null}

{step === 3 ? (
  <>
    {/* « Expériences », « Formation », « Compétences », « Langues »,
        « Certifications », « Centres d'intérêt », « Qualités »,
        « Sections personnalisées » existants, dans cet ordre */}
  </>
) : null}
```

- [ ] **Step 8: Ajouter l'étape 5 « Télécharger » et la navigation Retour/Suivant**

Après le dernier panneau d'étape 3 (avant la fermeture du `<div className="space-y-4">` de la colonne éditeur), ajouter :

```tsx
{step === 5 ? (
  <Panel title="Télécharger" description="Votre CV est prêt à être exporté.">
    <p className="text-sm text-muted">
      {draft.title} — {resume?.status === "complete" ? "CV complet" : "Brouillon"} ·{" "}
      {filled}/10 sections remplies
    </p>
    <div className="mt-3 flex flex-wrap gap-2">
      <Button onClick={() => handleExport("pdf")} disabled={!resume || busy}>
        <Download className="h-4 w-4" />
        Télécharger (PDF)
      </Button>
      <Button variant="navy" onClick={() => handleExport("docx")} disabled={!resume || busy}>
        <FileDown className="h-4 w-4" />
        DOCX
      </Button>
    </div>
  </Panel>
) : null}

<div className="flex items-center justify-between pt-1">
  <Button
    variant="secondary"
    onClick={() => goToStep((step - 1) as CvStep)}
    disabled={step === 1 || busy}
  >
    Retour
  </Button>
  <span className="text-xs text-muted">Étape {step} sur 5</span>
  <Button
    onClick={() => goToStep((step + 1) as CvStep)}
    disabled={step === 5 || busy}
  >
    Suivant
  </Button>
</div>
```

Note : le bouton PDF de l'étape 5 garde le libellé exact « Télécharger » en début de texte pour les tests existants qui cherchent `name: "Télécharger"` — vérifier : le nom accessible devient « Télécharger (PDF) » ; Task 2 adaptera le test en conséquence. Ne pas utiliser `exact: true` ailleurs sans adaptation.

- [ ] **Step 9: Vérifier la compilation**

Run: `cd frontend && npm run typecheck && npm run lint`
Expected: aucune erreur. Corriger les éventuels imports inutilisés (ex. si `Download`/`FileDown` ne sont plus utilisés qu'à l'étape 5, ils le sont toujours).

- [ ] **Step 10: (Désactivé) Commit** — ne pas exécuter. Voir Global Constraints.

---

### Task 2: e2e — adapter les tests existants et couvrir le parcours guidé

**Files:**
- Modify: `frontend/e2e/cv.spec.ts`

**Interfaces:**
- Consumes Task 1 : stepper « 1. Modèle » … « 5. Télécharger » (`aria-current="step"`), boutons « Retour »/« Suivant », étape par défaut 2 à l'ouverture d'un CV existant sans clé `cv-step:r1`, notice de création « Nouveau CV créé. Choisissez un modèle pour commencer. », boutons d'export uniquement à l'étape 5 (« Télécharger (PDF) », « DOCX »).
- Produces: suite e2e verte couvrant navigation, parcours complet, persistance d'étape, atterrissage après import.

- [ ] **Step 1: Adapter « creating a new CV adds it to the list » (ligne ~179)**

```ts
await expect(
  page.getByText("Nouveau CV créé. Choisissez un modèle pour commencer."),
).toBeVisible();
```

- [ ] **Step 2: Adapter « PDF export downloads a file »**

Avant `page.getByRole("button", { name: "Télécharger", exact: true }).click();` (ligne ~222), ajouter la navigation vers l'étape 5 et changer le sélecteur :

```ts
await page.getByRole("button", { name: /^5\. Télécharger$/ }).click();
const downloadPromise = page.waitForEvent("download");
await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
```

- [ ] **Step 3: Adapter « appearance panel shows all 12 templates grouped by family »**

Après l'attente du CV « CV Data » visible (ligne ~265), naviguer à l'étape 1 :

```ts
await page.getByRole("button", { name: /^1\. Modèle$/ }).click();
```

- [ ] **Step 4: Adapter « start/end dates can be picked by year (and optionally month) »**

Après la visibilité de « CV Data » (ligne ~292), naviguer à l'étape 3 pour les dates d'expérience :

```ts
await page.getByRole("button", { name: /^3\. Expériences$/ }).click();
```

Et avant le bloc « Birth date uses the same year picker » (ligne ~320), naviguer à l'étape 2 :

```ts
await page.getByRole("button", { name: /^2\. Informations$/ }).click();
```

- [ ] **Step 5: Adapter « CV preview reflects personal details, language and typography »**

« Situation matrimoniale » est à l'étape 2 (défaut à l'ouverture : inchangé). Avant la ligne `await page.getByLabel("Langue", { exact: true }).selectOption("en");` (~239), naviguer à l'étape 4 :

```ts
await page.getByRole("button", { name: /^4\. Design$/ }).click();
```

- [ ] **Step 6: Ajouter le test du parcours complet guidé** (à la fin du fichier)

```ts
test("guided flow: model → informations → experiences → design → download", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/resumes/r1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();

  // Étape 1 : modèle
  await page.getByRole("button", { name: /^1\. Modèle$/ }).click();
  await page.getByRole("button", { name: "Modèle Chrono" }).click();
  await page.getByRole("button", { name: "Suivant" }).click();

  // Étape 2 : informations
  await expect(page.getByLabel("Prénom")).toBeVisible();
  await page.getByLabel("Prénom").fill("Léa");
  await page.getByRole("button", { name: "Suivant" }).click();

  // Étape 3 : expériences
  await page.getByRole("button", { name: /ajouter une expérience/i }).click();
  await page.getByRole("button", { name: "Suivant" }).click();

  // Étape 4 : design
  await page.getByRole("button", { name: /couleur #/i }).first().click();
  await page.getByRole("button", { name: "Suivant" }).click();

  // Étape 5 : téléchargement
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("cv-data_cv.pdf");
});
```

- [ ] **Step 7: Ajouter le test de persistance d'étape**

```ts
test("guided flow remembers the current step per resume", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: /^4\. Design$/ }).click();
  await expect(page.getByLabel("Taille du texte", { exact: true })).toBeVisible();

  await page.reload();
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await expect(page.getByLabel("Taille du texte", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: /^4\. Design$/ })).toHaveAttribute(
    "aria-current",
    "step",
  );
});
```

- [ ] **Step 8: Vérifier l'atterrissage étape 2 après import**

Dans « imported CV content is shown in the preview… », après le clic « Remplacer le CV courant » (~373), ajouter :

```ts
await expect(
  page.getByRole("button", { name: /^2\. Informations$/ }),
).toHaveAttribute("aria-current", "step");
```

- [ ] **Step 9: Lancer la suite e2e**

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts`
Expected: tous les tests passent (9 existants adaptés + 2 nouveaux = 11). Si un test échoue sur un libellé, corriger le test pour matcher l'UI réelle de Task 1 (ne pas modifier Task 1 pour un simple libellé, sauf incohérence avec le spec).

- [ ] **Step 10: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Vérification finale + rebuild Docker

**Files:**
- Aucun fichier modifié sauf correctif minimal si un gate échoue sur le code des Tasks 1-2 (le rapporter explicitement).

**Interfaces:**
- Consumes: Tasks 1-2 terminées.

- [ ] **Step 1: Gates frontend complètes**

Run: `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`
Expected: tout vert (vitest 5/5, e2e 11/11).

- [ ] **Step 2: Rebuild et contrôle Docker**

Run: `docker compose up -d --build frontend` (depuis `/home/laura/WorkAI`)
puis : `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:59124/cv`
Expected: `200`.

- [ ] **Step 3: Rapport**

Écrire le rapport dans le fichier de rapport demandé par le contrôleur, avec sorties des gates et tout correctif appliqué (ou « aucun »).

- [ ] **Step 4: (Désactivé) Commit** — ne pas exécuter.
