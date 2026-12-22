# Assistant d'import CV dédié — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transformer la carte d'import en assistant en 4 temps — Dépôt (glisser-déposer) → Extraction/rubriques → Correction pré-génération → Génération puis téléchargement PDF/DOCX proposé.

**Architecture:** Frontend uniquement, dans `frontend/app/(dashboard)/cv/page.tsx`. `POST /cv/import` (inchangé) renvoie déjà `{ content, warnings }` : l'assistant retient ce contenu éditable (`parsedContent`) et ne crée/remplace le CV qu'au clic « Générer », puis propose le téléchargement dans un panneau final avant de fermer vers l'éditeur guidé (étape 2).

**Tech Stack:** Next.js (App Router), React, TypeScript, Playwright (e2e), Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-15-cv-import-wizard-design.md`

## Global Constraints

- Interface en français ; textes exacts : « Déposez votre fichier ici, ou cliquez pour choisir », « Extraction des informations et reconnaissance des rubriques… », « Vérifiez les informations extraites », « Remplacer le CV courant », « Créer un nouveau CV », « Générer le CV », « Télécharger (PDF) », « DOCX », « Modifier dans l'éditeur ».
- Formats acceptés inchangés : `.pdf`, `.doc`, `.docx`, 20 Mo max (validation serveur).
- Aucun changement backend ; seuls fichiers touchés : `frontend/app/(dashboard)/cv/page.tsx` et `frontend/e2e/cv.spec.ts`.
- Parcours LinkedIn guidé inchangé (`pdf_required`), en bloc secondaire sous l'assistant.
- **Ne jamais commiter** (l'étape « Commit » de chaque tâche est désactivée par décision utilisateur permanente).

---

### Task 1: Assistant d'import dans `cv/page.tsx` (états, dépôt, extraction, correction, génération, téléchargement)

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx` uniquement

**Interfaces:**
- Consumes: `importResumeFile(file): Promise<CvImportResult>` (`{ content: ResumeContent; warnings: string[] }`, `frontend/lib/cv-api.ts:144-147,209`), `cvApi.create/update`, `selectCreated`, `handleExport(format)`, `suggestResumeTitle`, `storeStep`, types `ResumeContent`/`ResumeBasics` déjà importés, icônes `Upload`/`Loader2`/`Download`/`FileDown` déjà importées.
- Produces: états `importStep`, `parsedContent`, `importDragActive` ; fonctions `startExtraction(file)`, `updateParsedBasics(patch)`, `generateImport(mode)`, `resetImportWizard()` ; zone de dépôt `data-testid="import-dropzone"`, `aria-label="Fichier CV à importer"` conservé sur l'input. Task 2 (e2e) consomme ces libellés/testid exacts.

Repères actuels (à retrouver par contenu si les lignes ont bougé) : états import ~317-322 (`importOpen`, `pendingImport`) ; `runImport` ~512-559 ; `handleImportFile` ~561-570 ; bouton toggle « Importer » du header ~672 ; carte d'import ~707-796 ; alerte warnings globale ~696-705 (conservée telle quelle).

- [ ] **Step 1: Nouveaux états de l'assistant**

Remplacer la ligne d'état `pendingImport` (~321) par :

```tsx
const [importStep, setImportStep] = useState<"drop" | "extracting" | "review" | "done">("drop");
const [parsedContent, setParsedContent] = useState<ResumeContent | null>(null);
const [importDragActive, setImportDragActive] = useState(false);
```

- [ ] **Step 2: `resetImportWizard` + `updateParsedBasics`**

Près des autres helpers du composant (après `goToStep`), ajouter :

```tsx
const resetImportWizard = useCallback(() => {
  setImportStep("drop");
  setParsedContent(null);
  setImportDragActive(false);
}, []);

const updateParsedBasics = (patch: Partial<ResumeBasics>) =>
  setParsedContent((current) =>
    current ? { ...current, basics: { ...current.basics, ...patch } } : current,
  );
```

- [ ] **Step 3: Remplacer `runImport` + `handleImportFile` par `startExtraction` + `generateImport`**

Supprimer les deux fonctions actuelles (~512-570) et les remplacer par :

```tsx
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
    setError(
      messageFor(err, "Import impossible. Le fichier doit être un PDF ou un Word (.doc/.docx)."),
    );
  } finally {
    setBusy(false);
  }
};

const generateImport = async (mode: "new" | "replace") => {
  if (!parsedContent) return;
  const content = parsedContent;
  clearMessages();
  setBusy(true);
  try {
    if (mode === "replace" && resume) {
      const updated = await cvApi.update(resume.id, { content });
      const nextDraft = toDraft(updated);
      lastSavedRef.current = JSON.stringify(nextDraft);
      setSummaries((items) =>
        (items ?? []).map((item) => (item.id === updated.id ? summaryOf(updated) : item)),
      );
      setResume(updated);
      setDraft(nextDraft);
      setStep(2);
      storeStep(resume.id, 2);
      setSaveState("saved");
      setNotice(
        "CV importé dans le CV courant. Vérifiez et complétez les informations détectées.",
      );
    } else {
      const created = await cvApi.create({
        title: suggestResumeTitle(content),
        template_key: draft?.template_key ?? "classic",
        accent_color: draft?.accent_color ?? "#2563EB",
        font_family: draft?.font_family ?? "helvetica",
        font_size: draft?.font_size ?? 10,
        line_spacing: draft?.line_spacing ?? 1.15,
        language: draft?.language ?? "fr",
        content,
      });
      selectCreated(created);
      setStep(2);
      storeStep(created.id, 2);
      setNotice("CV importé. Vérifiez et complétez les informations détectées.");
    }
    setImportStep("done");
  } catch (err) {
    setImportStep("review");
    setError(messageFor(err, "Import impossible. Le fichier doit être un PDF ou un Word (.doc/.docx)."));
  } finally {
    setBusy(false);
  }
};
```

- [ ] **Step 4: Réinitialiser l'assistant à la fermeture de la carte**

Bouton toggle « Importer » du header (~672) : remplacer `setPendingImport(null);` par `resetImportWizard();` (le toggle continue de basculer `importOpen`).

- [ ] **Step 5: Remplacer la carte d'import par l'assistant + bloc LinkedIn**

Remplacer tout le bloc `CardContent` actuel de la carte d'import (~716-794) par :

```tsx
<CardContent className="space-y-6">
  {importStep === "drop" ? (
    <div className="space-y-2">
      <div
        data-testid="import-dropzone"
        onDragOver={(event) => {
          event.preventDefault();
          setImportDragActive(true);
        }}
        onDragLeave={() => setImportDragActive(false)}
        onDrop={(event) => {
          event.preventDefault();
          setImportDragActive(false);
          const file = event.dataTransfer.files?.[0];
          if (file) void startExtraction(file);
        }}
        className={cn(
          "rounded-lg border-2 border-dashed p-6 text-center transition-colors",
          importDragActive ? "border-blue bg-blue/5" : "border-border",
        )}
      >
        <p className="text-sm font-medium text-foreground">
          Déposez votre fichier ici, ou cliquez pour choisir
        </p>
        <p className="mt-1 text-xs text-muted">
          PDF ou Word (.doc/.docx), 20 Mo maximum. Le contenu est converti en champs
          éditables.
        </p>
        <Button
          variant="secondary"
          size="sm"
          className="mt-3"
          onClick={() => importInputRef.current?.click()}
          disabled={busy}
        >
          <Upload className="h-4 w-4" />
          Choisir un fichier
        </Button>
      </div>
      <Input
        ref={importInputRef}
        aria-label="Fichier CV à importer"
        type="file"
        accept=".pdf,.doc,.docx"
        className="hidden"
        onChange={(event) => {
          const file = event.target.files?.[0] ?? undefined;
          event.target.value = "";
          if (file) void startExtraction(file);
        }}
        disabled={busy}
      />
    </div>
  ) : null}

  {importStep === "extracting" ? (
    <div className="flex items-center gap-2 py-6 text-sm text-muted">
      <Loader2 className="h-4 w-4 animate-spin" />
      Extraction des informations et reconnaissance des rubriques…
    </div>
  ) : null}

  {importStep === "review" && parsedContent ? (
    <div className="space-y-4">
      <p className="text-sm font-medium text-foreground">Vérifiez les informations extraites</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Prénom">
          <Input
            aria-label="Prénom"
            value={parsedContent.basics.first_name}
            onChange={(event) => updateParsedBasics({ first_name: event.target.value })}
          />
        </Field>
        <Field label="Nom">
          <Input
            aria-label="Nom"
            value={parsedContent.basics.last_name}
            onChange={(event) => updateParsedBasics({ last_name: event.target.value })}
          />
        </Field>
        <Field label="Titre professionnel" className="sm:col-span-2">
          <Input
            value={parsedContent.basics.headline}
            onChange={(event) => updateParsedBasics({ headline: event.target.value })}
            placeholder="Data Analyst senior"
          />
        </Field>
        <Field label="Email">
          <Input
            type="email"
            value={parsedContent.basics.email}
            onChange={(event) => updateParsedBasics({ email: event.target.value })}
          />
        </Field>
        <Field label="Téléphone">
          <Input
            value={parsedContent.basics.phone}
            onChange={(event) => updateParsedBasics({ phone: event.target.value })}
          />
        </Field>
        <Field label="Ville">
          <Input
            value={parsedContent.basics.city}
            onChange={(event) => updateParsedBasics({ city: event.target.value })}
          />
        </Field>
      </div>
      <Field label="Accroche">
        <Input
          aria-label="Accroche"
          value={parsedContent.summary}
          onChange={(event) =>
            setParsedContent((current) =>
              current ? { ...current, summary: event.target.value } : current,
            )
          }
        />
      </Field>
      {[
        ["Expériences", parsedContent.experiences.length],
        ["Formation", parsedContent.education.length],
        ["Compétences", parsedContent.skills.length],
        ["Langues", parsedContent.languages.length],
        ["Certifications", parsedContent.certifications.length],
        ["Centres d'intérêt", parsedContent.interests.length],
        ["Qualités", parsedContent.qualities.length],
        ["Sections personnalisées", parsedContent.custom_sections.length],
      ]
        .filter(([, count]) => count > 0)
        .map(([label, count]) => (
          <p key={label} className="text-xs text-muted">
            {label} : {count}
          </p>
        ))}
      {importWarnings.length > 0 ? (
        <Alert variant="warning" title="Import partiel">
          Certaines informations n&apos;ont pas été détectées :
          <ul className="mt-1 list-disc pl-4">
            {importWarnings.map((warning) => (
              <li key={warning}>{warning}</li>
            ))}
          </ul>
        </Alert>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button
          variant="ghost"
          size="sm"
          onClick={() => resetImportWizard()}
          disabled={busy}
        >
          Annuler
        </Button>
        {resume ? (
          <>
            <Button
              variant="navy"
              size="sm"
              onClick={() => void generateImport("replace")}
              disabled={busy}
            >
              Remplacer le CV courant
            </Button>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => void generateImport("new")}
              disabled={busy}
            >
              Créer un nouveau CV
            </Button>
          </>
        ) : (
          <Button size="sm" onClick={() => void generateImport("new")} disabled={busy}>
            Générer le CV
          </Button>
        )}
      </div>
    </div>
  ) : null}

  {importStep === "done" ? (
    <div className="space-y-3">
      <p className="text-sm font-medium text-foreground">Votre CV a été généré.</p>
      <p className="text-xs text-muted">
        Vous pouvez le télécharger immédiatement ou continuer à le modifier dans
        l&apos;éditeur.
      </p>
      <div className="flex flex-wrap gap-2">
        <Button onClick={() => handleExport("pdf")} disabled={!resume || busy}>
          <Download className="h-4 w-4" />
          Télécharger (PDF)
        </Button>
        <Button variant="navy" onClick={() => handleExport("docx")} disabled={!resume || busy}>
          <FileDown className="h-4 w-4" />
          DOCX
        </Button>
        <Button
          variant="secondary"
          onClick={() => {
            setImportOpen(false);
            resetImportWizard();
          }}
          disabled={busy}
        >
          Modifier dans l&apos;éditeur
        </Button>
      </div>
    </div>
  ) : null}

  <div className="space-y-2 border-t border-border pt-4">
    {/* Bloc LinkedIn existant, inchangé */}
  </div>
</CardContent>
```

Dans le bloc LinkedIn conservé : garder exactement le contenu actuel (« Depuis LinkedIn », input URL, bouton Continuer, tips). Le texte d'aide actuel dit « puis importez-le ci-contre » — le remplacer par « puis importez ce PDF ci-dessus. » (l'assistant est maintenant au-dessus).

Note accessibilité : le bouton « Choisir un fichier » déclenche l'input caché via `importInputRef` — vérifier que le ref reste attaché à l'input rendu (il l'est dans le snippet ci-dessus).

- [ ] **Step 6: Supprimer les reliquats**

Vérifier qu'il ne reste aucune référence à `pendingImport`, `handleImportFile` ou `runImport` (grep dans le fichier). L'alerte warnings globale au-dessus de l'éditeur (~696-705) est conservée.

- [ ] **Step 7: Vérifier la compilation**

Run: `cd frontend && npm run typecheck && npm run lint`
Expected: aucune erreur.

- [ ] **Step 8: (Désactivé) Commit** — ne pas exécuter.

---

### Task 2: e2e — assistant d'import (revue, correction pré-génération, dépôt, téléchargement)

**Files:**
- Modify: `frontend/e2e/cv.spec.ts` uniquement

**Interfaces:**
- Consumes Task 1 : dropzone `data-testid="import-dropzone"` (« Déposez votre fichier ici… »), input `aria-label="Fichier CV à importer"`, écran de revue « Vérifiez les informations extraites » (champs Prénom/Nom/…, boutons « Remplacer le CV courant »/« Créer un nouveau CV »/« Générer le CV »/« Annuler »), panneau final « Votre CV a été généré. » avec « Télécharger (PDF) »/« DOCX »/« Modifier dans l'éditeur ».
- Helpers existants réutilisés tels quels : `mockWorkspace`, `mockResume`, `content`, `resume` (r1 « CV Data »).

- [ ] **Step 1: Adapter « imported CV content is shown in the preview, including custom sections »**

Après la sélection du fichier (actuellement ~366-373), remplacer l'attente de l'alerte « Un CV est ouvert » par la revue, puis génération, puis le panneau final :

```ts
await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
await page.getByRole("button", { name: "Modifier dans l'éditeur" }).click();
```

Le reste du test (assertions d'aperçu + `aria-current` étape 2) est inchangé.

- [ ] **Step 2: Réécrire « import while a CV is open asks to replace or create »**

Renommer en « import review asks to replace or create after correcting extracted data » et adapter le corps :

```ts
test("import review asks to replace or create after correcting extracted data", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();

  const fileInput = page.getByLabel("Fichier CV à importer");
  const docFile = {
    name: "cv.doc",
    mimeType: "application/msword",
    buffer: Buffer.from("legacy word"),
  };

  await fileInput.setInputFiles(docFile);
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await expect(page.getByLabel("Prénom")).toHaveValue("Amina");
  await expect(page.getByRole("button", { name: "Remplacer le CV courant" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Créer un nouveau CV" })).toBeVisible();

  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(page.getByText("Vérifiez les informations extraites")).toBeHidden();

  await fileInput.setInputFiles(docFile);
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
  await page.getByRole("button", { name: "Créer un nouveau CV" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
  await expect(page.getByRole("button", { name: /télécharger \(pdf\)/i })).toBeVisible();
  await expect(page.getByRole("button", { name: "DOCX" })).toBeVisible();
});
```

- [ ] **Step 3: Nouveau test — correction pré-génération reflétée dans le payload**

```ts
test("correcting an extracted field before generation is sent to the API", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });
  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();

  await page.getByLabel("Prénom").fill("Zoé");
  const createRequest = page.waitForRequest(
    (request) =>
      request.method() === "POST" &&
      request.url().endsWith("/api/v1/cv/resumes"),
  );
  await page.getByRole("button", { name: "Créer un nouveau CV" }).click();
  const request = await createRequest;
  const payload = request.postDataJSON() as {
    content: { basics: { first_name: string } };
  };
  expect(payload.content.basics.first_name).toBe("Zoé");
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();
});
```

- [ ] **Step 4: Nouveau test — dépôt glisser-déposer**

```ts
test("drag and drop starts the import review", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();

  await page.evaluate(() => {
    const zone = document.querySelector<HTMLElement>("[data-testid='import-dropzone']");
    if (!zone) throw new Error("dropzone introuvable");
    const transfer = new DataTransfer();
    transfer.items.add(new File(["%PDF-1.4 drop"], "cv.pdf", { type: "application/pdf" }));
    zone.dispatchEvent(
      new DragEvent("drop", { bubbles: true, cancelable: true, dataTransfer: transfer }),
    );
  });

  await expect(page.getByText("Vérifiez les informations extraites")).toBeVisible();
});
```

- [ ] **Step 5: Nouveau test — téléchargement depuis le panneau final (mode remplacement)**

```ts
test("final import panel downloads the generated CV as PDF", async ({ page }) => {
  await mockWorkspace(page);
  await mockResume(page);
  await page.route("**/api/v1/cv/import", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ content, warnings: [] }),
    }),
  );
  await page.route("**/api/v1/cv/resumes/r1/export*", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/pdf",
      body: Buffer.from("%PDF-1.4 test"),
    }),
  );

  await page.goto("/cv");
  await expect(page.getByText("CV Data", { exact: true }).first()).toBeVisible();
  await page.getByRole("button", { name: "Importer", exact: true }).click();
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();
  await expect(page.getByText("Votre CV a été généré.")).toBeVisible();

  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: /télécharger \(pdf\)/i }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toBe("cv-data_cv.pdf");
});
```

- [ ] **Step 6: Lancer toute la suite e2e**

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts`
Expected: tous les tests passent (11 actuels adaptés + 3 nouveaux = 14). Si un sélecteur échoue, corriger le test pour matcher l'UI réelle de Task 1 ; ne pas modifier `page.tsx` pour un simple libellé, sauf incohérence avec le spec (le signaler dans le rapport).

- [ ] **Step 7: (Désactivé) Commit** — ne pas exécuter.

---

### Task 3: Vérification finale + rebuild Docker frontend

**Files:**
- Aucun fichier modifié sauf correctif minimal si un gate échoue sur le code des Tasks 1-2 (le rapporter explicitement).

**Interfaces:**
- Consumes: Tasks 1-2 terminées.

- [ ] **Step 1: Gates frontend complètes**

Run: `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`
Expected: tout vert (vitest 5/5, e2e 14/14).

- [ ] **Step 2: Rebuild et contrôle Docker**

Run: `docker compose up -d --build frontend` (depuis `/home/laura/WorkAI` ; en cas d'échec réseau au build, relancer la même commande une fois)
puis : `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:59124/cv`
Expected: `200`.

- [ ] **Step 3: Rapport**

Écrire le rapport dans le fichier demandé par le contrôleur, avec sorties des gates et tout correctif appliqué (ou « aucun »).

- [ ] **Step 4: (Désactivé) Commit** — ne pas exécuter.
