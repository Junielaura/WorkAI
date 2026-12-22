# Parité cv.fr — import PDF/Word Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Accepter les fichiers Word `.doc` à l'import et, lorsqu'un CV est ouvert, laisser l'utilisateur choisir entre remplacer son contenu ou créer un nouveau CV.

**Architecture:** Ajout d'un extracteur `.doc` basé sur `antiword` dans le service d'extraction existant, exposition de `.doc` dans l'API d'import, puis ajout d'un état `pendingImport` et d'un encart de choix inline dans la page CV. Le remplacement réutilise l'endpoint `PATCH /cv/resumes/{id}` existant.

**Tech Stack:** FastAPI, Python 3.12, `antiword` (apt), Next.js/React, TypeScript, Vitest, Playwright.

## Global Constraints

- Formats d'import acceptés : `.pdf`, `.doc`, `.docx` (et rien d'autre).
- Extraction `.doc` : `antiword -m UTF-8.txt`, timeout 20 s, erreur claire si indisponible ou illisible.
- Conserver l'export DOCX et le parcours LinkedIn guidé (`pdf_required`).
- Textes UI en français, cohérents avec l'existant.
- Aucune dépendance Python supplémentaire.
- Ne jamais commiter sans confirmation explicite de l'utilisateur.
- Vérifications finales : `pytest`, `ruff`, `npm run typecheck`, `npm run lint`, `npm run test`, `npm run test:e2e -- e2e/cv.spec.ts`.

---

### Task 1: Extraction backend des fichiers `.doc`

**Files:**
- Modify: `backend/app/services/extraction.py`
- Test: `backend/tests/test_extraction.py`

**Interfaces:**
- Consumes: `ExtractedBlock`, `UnsupportedMediaTypeError`, `_EXTRACTORS`.
- Produces:
  - `_extract_doc(path: Path) -> list[ExtractedBlock]`
  - entrée `_EXTRACTORS[".doc"]`

- [ ] **Step 1: Write the failing tests**

Ajouter en tête de `backend/tests/test_extraction.py` :

```python
from types import SimpleNamespace

import pytest

from app.core.errors import UnsupportedMediaTypeError
from app.services import extraction
```

Puis ajouter à la fin du fichier :

```python
def test_extract_doc_uses_antiword(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    calls = {}

    def fake_run(args, **kwargs):
        calls["args"] = args
        calls["kwargs"] = kwargs
        return SimpleNamespace(returncode=0, stdout="Jean Dupont\nData Analyst\n", stderr="")

    monkeypatch.setattr(extraction.shutil, "which", lambda name: "/usr/bin/antiword")
    monkeypatch.setattr(extraction.subprocess, "run", fake_run)

    blocks = extraction.extract_blocks(path, ".doc")

    assert len(blocks) == 1
    assert blocks[0].text == "Jean Dupont\nData Analyst"
    assert blocks[0].locator == "doc"
    assert calls["args"][:3] == ["/usr/bin/antiword", "-m", "UTF-8.txt"]
    assert str(path) in calls["args"]


def test_extract_doc_requires_antiword(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    monkeypatch.setattr(extraction.shutil, "which", lambda name: None)

    with pytest.raises(UnsupportedMediaTypeError, match="indisponible"):
        extraction.extract_blocks(path, ".doc")


def test_extract_doc_rejects_empty_output(monkeypatch, tmp_path):
    path = tmp_path / "cv.doc"
    path.write_bytes(b"legacy word")
    monkeypatch.setattr(extraction.shutil, "which", lambda name: "/usr/bin/antiword")
    monkeypatch.setattr(
        extraction.subprocess,
        "run",
        lambda args, **kwargs: SimpleNamespace(returncode=0, stdout="   \n", stderr=""),
    )

    with pytest.raises(UnsupportedMediaTypeError, match="Impossible de lire"):
        extraction.extract_blocks(path, ".doc")
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && pytest tests/test_extraction.py::test_extract_doc_uses_antiword tests/test_extraction.py::test_extract_doc_requires_antiword tests/test_extraction.py::test_extract_doc_rejects_empty_output -v`

Expected: FAIL (`shutil`/`subprocess` absents, `.doc` non supporté, messages différents).

- [ ] **Step 3: Implement `_extract_doc`**

Dans `backend/app/services/extraction.py`, remplacer le bloc d'imports :

```python
import csv
import io
import re
from dataclasses import dataclass
from pathlib import Path
```

par :

```python
import csv
import io
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
```

Insérer la fonction juste après `_extract_csv` (avant `_EXTRACTORS`) :

```python
def _extract_doc(path: Path) -> list[ExtractedBlock]:
    binary = shutil.which("antiword")
    if binary is None:
        raise UnsupportedMediaTypeError(
            "Lecture des fichiers Word (.doc) indisponible. Réenregistrez le CV en .docx ou PDF."
        )
    try:
        completed = subprocess.run(
            [binary, "-m", "UTF-8.txt", str(path)],
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        completed = None
    text = completed.stdout.strip() if completed is not None and completed.returncode == 0 else ""
    if not text:
        raise UnsupportedMediaTypeError(
            "Impossible de lire ce fichier Word (.doc). Réenregistrez-le en .docx ou PDF."
        )
    return [ExtractedBlock(text=text, locator="doc")]
```

Puis enregistrer l'extracteur :

```python
_EXTRACTORS = {
    ".pdf": _extract_pdf,
    ".doc": _extract_doc,
    ".docx": _extract_docx,
    ".xlsx": _extract_xlsx,
    ".csv": _extract_csv,
}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && pytest tests/test_extraction.py -q`

Expected: PASS.

- [ ] **Step 5: Lint**

Run: `cd backend && ruff check app/services/extraction.py tests/test_extraction.py && ruff format --check app/services/extraction.py tests/test_extraction.py`

Expected: `All checks passed!` et `2 files already formatted` (sinon lancer `ruff format` sur ces deux fichiers).

- [ ] **Step 6: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add backend/app/services/extraction.py backend/tests/test_extraction.py
git commit -m "feat(cv): extract legacy Word .doc files with antiword"
```

---

### Task 2: Accepter `.doc` dans l'API d'import et l'image Docker

**Files:**
- Modify: `backend/app/modules/cv/router.py:32`
- Modify: `backend/Dockerfile`
- Test: `backend/tests/test_cv.py`

**Interfaces:**
- Consumes: `_EXTRACTORS[".doc"]` (Task 1), `extract_blocks`.
- Produces: `IMPORT_EXTENSIONS` incluant `.doc`.

- [ ] **Step 1: Write the failing test**

Ajouter à la fin de `backend/tests/test_cv.py` :

```python
def test_cv_import_accepts_doc(client, register, monkeypatch) -> None:
    from app.services import extraction

    monkeypatch.setitem(
        extraction._EXTRACTORS,
        ".doc",
        lambda path: [
            extraction.ExtractedBlock(text="Jean Dupont\nData Analyst\njean@example.com")
        ],
    )
    headers = _auth(client, register, "import-doc@example.com")

    imported = client.post(
        "/api/v1/cv/import",
        files={"file": ("cv.doc", b"legacy word", "application/msword")},
        headers=headers,
    )

    assert imported.status_code == 200, imported.text
    assert imported.json()["content"]["basics"]["first_name"] == "Jean"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && pytest tests/test_cv.py::test_cv_import_accepts_doc -v`

Expected: FAIL avec `415` (`.doc` absent de `IMPORT_EXTENSIONS`).

- [ ] **Step 3: Accepter l'extension**

Dans `backend/app/modules/cv/router.py`, remplacer :

```python
IMPORT_EXTENSIONS = {".pdf", ".docx"}
```

par :

```python
IMPORT_EXTENSIONS = {".pdf", ".doc", ".docx"}
```

- [ ] **Step 4: Installer antiword dans l'image backend**

Dans `backend/Dockerfile`, remplacer :

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*
```

par :

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libpq-dev curl antiword \
    && rm -rf /var/lib/apt/lists/*
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && pytest tests/test_cv.py::test_cv_import_accepts_doc tests/test_cv.py::test_cv_import_pdf_docx_and_linkedin tests/test_extraction.py -q`

Expected: PASS.

- [ ] **Step 6: Lint**

Run: `cd backend && ruff check app/modules/cv/router.py tests/test_cv.py && ruff format --check app/modules/cv/router.py tests/test_cv.py`

Expected: `All checks passed!`.

- [ ] **Step 7: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add backend/app/modules/cv/router.py backend/Dockerfile backend/tests/test_cv.py
git commit -m "feat(cv): accept Word .doc uploads and install antiword"
```

---

### Task 3: Choix « remplacer / créer » et formats dans l'interface

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx`
- Test: `frontend/e2e/cv.spec.ts`

**Interfaces:**
- Consumes: `importResumeFile`, `cvApi.update`, `cvApi.create`, `toDraft`, `selectCreated`, `suggestResumeTitle`.
- Produces: état `pendingImport`, fonctions `runImport(file, mode)` et `handleImportFile(file)`.

- [ ] **Step 1: Write the failing e2e tests**

Dans `frontend/e2e/cv.spec.ts`, remplacer le corps du test existant `imported CV content is shown in the preview, including custom sections` à partir de la ligne `await page.getByLabel("Fichier CV à importer").setInputFiles({` par :

```tsx
  await page.getByLabel("Fichier CV à importer").setInputFiles({
    name: "cv.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4 import"),
  });

  await expect(page.getByText("Un CV est ouvert")).toBeVisible();
  await page.getByRole("button", { name: "Remplacer le CV courant" }).click();

  const preview = page.getByRole("article", { name: /aperçu du cv/i });
  await expect(preview.getByText("Analysé les données")).toBeVisible();
  await expect(preview.getByText("Projets", { exact: true })).toBeVisible();
  await expect(preview.getByText("Refonte plateforme")).toBeVisible();
  await expect(preview.getByText("Migration cloud")).toBeVisible();
  await expect(preview.getByText("Qualités", { exact: true })).toBeVisible();
  await expect(preview.getByText("Autonome")).toBeVisible();
```

Puis ajouter à la fin du fichier :

```tsx
test("import while a CV is open asks to replace or create", async ({ page }) => {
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
  await expect(page.getByText("Un CV est ouvert")).toBeVisible();
  await expect(page.getByRole("button", { name: "Remplacer le CV courant" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Créer un nouveau CV" })).toBeVisible();

  await page.getByRole("button", { name: "Annuler" }).click();
  await expect(page.getByText("Un CV est ouvert")).toBeHidden();

  await fileInput.setInputFiles(docFile);
  await expect(page.getByText("Un CV est ouvert")).toBeVisible();
  await page.getByRole("button", { name: "Créer un nouveau CV" }).click();
  await expect(page.getByText("Un CV est ouvert")).toBeHidden();
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts`

Expected: FAIL (aucun encart « Un CV est ouvert » : l'import démarre immédiatement).

- [ ] **Step 3: Ajouter l'état `pendingImport`**

Dans `frontend/app/(dashboard)/cv/page.tsx`, après :

```tsx
  const [importWarnings, setImportWarnings] = useState<string[]>([]);
```

ajouter :

```tsx
  const [pendingImport, setPendingImport] = useState<{ file: File } | null>(null);
```

- [ ] **Step 4: Refactorer le traitement de l'import**

Remplacer entièrement :

```tsx
  const handleImportFile = async (file?: File) => {
    if (!file) return;
    clearMessages();
    setBusy(true);
    setImportWarnings([]);
    try {
      const result = await importResumeFile(file);
      const created = await cvApi.create({
        title: suggestResumeTitle(result.content),
        template_key: draft?.template_key ?? "classic",
        accent_color: draft?.accent_color ?? "#2563EB",
        font_family: draft?.font_family ?? "helvetica",
        font_size: draft?.font_size ?? 10,
        line_spacing: draft?.line_spacing ?? 1.15,
        language: draft?.language ?? "fr",
        content: result.content,
      });
      selectCreated(created);
      setImportWarnings(result.warnings);
      setImportOpen(false);
      setNotice("CV importé. Vérifiez et complétez les informations détectées.");
    } catch (err) {
      setError(messageFor(err, "Import impossible. Le fichier doit être un PDF ou un DOCX."));
    } finally {
      setBusy(false);
      if (importInputRef.current) importInputRef.current.value = "";
    }
  };
```

par :

```tsx
  const runImport = async (file: File, mode: "new" | "replace") => {
    clearMessages();
    setBusy(true);
    setImportWarnings([]);
    try {
      const result = await importResumeFile(file);
      if (mode === "replace" && resume) {
        const updated = await cvApi.update(resume.id, { content: result.content });
        const nextDraft = toDraft(updated);
        lastSavedRef.current = JSON.stringify(nextDraft);
        setSummaries((items) =>
          (items ?? []).map((item) => (item.id === updated.id ? summaryOf(updated) : item)),
        );
        setResume(updated);
        setDraft(nextDraft);
        setSaveState("saved");
        setNotice(
          "CV importé dans le CV courant. Vérifiez et complétez les informations détectées.",
        );
      } else {
        const created = await cvApi.create({
          title: suggestResumeTitle(result.content),
          template_key: draft?.template_key ?? "classic",
          accent_color: draft?.accent_color ?? "#2563EB",
          font_family: draft?.font_family ?? "helvetica",
          font_size: draft?.font_size ?? 10,
          line_spacing: draft?.line_spacing ?? 1.15,
          language: draft?.language ?? "fr",
          content: result.content,
        });
        selectCreated(created);
        setNotice("CV importé. Vérifiez et complétez les informations détectées.");
      }
      setImportWarnings(result.warnings);
      setPendingImport(null);
      setImportOpen(false);
    } catch (err) {
      setError(
        messageFor(err, "Import impossible. Le fichier doit être un PDF ou un Word (.doc/.docx)."),
      );
    } finally {
      setBusy(false);
    }
  };

  const handleImportFile = (file?: File) => {
    if (!file) return;
    if (resume) {
      clearMessages();
      setImportWarnings([]);
      setPendingImport({ file });
      return;
    }
    void runImport(file, "new");
  };
```

- [ ] **Step 5: Mettre à jour l'ouverture/fermeture de l'import**

Remplacer :

```tsx
          <Button variant="secondary" onClick={() => setImportOpen((value) => !value)}>
            <Upload className="h-4 w-4" />
            Importer
          </Button>
```

par :

```tsx
          <Button
            variant="secondary"
            onClick={() => {
              setImportOpen((value) => !value);
              setPendingImport(null);
            }}
          >
            <Upload className="h-4 w-4" />
            Importer
          </Button>
```

- [ ] **Step 6: Mettre à jour les textes et le sélecteur de fichier**

Remplacer :

```tsx
            <CardDescription>
              Repartez d&apos;un PDF ou DOCX pour préremplir votre brouillon éditable.
            </CardDescription>
```

par :

```tsx
            <CardDescription>
              Repartez d&apos;un PDF ou Word (.doc/.docx) pour préremplir votre brouillon
              éditable.
            </CardDescription>
```

Remplacer :

```tsx
              <Label>Depuis un fichier PDF ou DOCX</Label>
              <Input
                ref={importInputRef}
                aria-label="Fichier CV à importer"
                type="file"
                accept=".pdf,.docx"
                onChange={(event) => handleImportFile(event.target.files?.[0])}
                disabled={busy}
              />
              <p className="text-xs text-muted">
                20 Mo maximum. Le contenu est converti en champs éditables, sans OCR.
              </p>
```

par :

```tsx
              <Label>Depuis un fichier PDF ou Word (.doc/.docx)</Label>
              <Input
                ref={importInputRef}
                aria-label="Fichier CV à importer"
                type="file"
                accept=".pdf,.doc,.docx"
                onChange={(event) => {
                  const file = event.target.files?.[0] ?? undefined;
                  event.target.value = "";
                  handleImportFile(file);
                }}
                disabled={busy}
              />
              <p className="text-xs text-muted">
                20 Mo maximum. Le contenu est converti en champs éditables.
              </p>
              {pendingImport ? (
                <Alert variant="info" title="Un CV est ouvert">
                  <p>Que faire du contenu importé ?</p>
                  <div className="mt-2 flex flex-wrap gap-2">
                    <Button
                      variant="navy"
                      size="sm"
                      onClick={() => void runImport(pendingImport.file, "replace")}
                      disabled={busy}
                    >
                      Remplacer le CV courant
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void runImport(pendingImport.file, "new")}
                      disabled={busy}
                    >
                      Créer un nouveau CV
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        setPendingImport(null);
                        if (importInputRef.current) importInputRef.current.value = "";
                      }}
                      disabled={busy}
                    >
                      Annuler
                    </Button>
                  </div>
                </Alert>
              ) : null}
```

- [ ] **Step 7: Typecheck, lint et tests unitaires**

Run: `cd frontend && npm run typecheck && npm run lint && npm run test`

Expected: PASS sans avertissement.

- [ ] **Step 8: Run e2e to verify it passes**

Run: `cd frontend && npm run test:e2e -- e2e/cv.spec.ts`

Expected: PASS (9 tests, dont le nouveau).

- [ ] **Step 9: Commit (sur confirmation explicite)**

```bash
cd /home/laura/WorkAI
git add "frontend/app/(dashboard)/cv/page.tsx" frontend/e2e/cv.spec.ts
git commit -m "feat(cv): ask to replace or create when importing a resume"
```

---

### Task 4: Vérification finale et rebuild Docker

**Files:** aucun (vérification).

- [ ] **Step 1: Backend complet pertinent**

Run: `cd backend && pytest tests/test_extraction.py tests/test_cv.py tests/test_cv_import.py -q`

Expected: PASS.

- [ ] **Step 2: Lint backend**

Run: `cd backend && ruff check app tests && ruff format --check app tests`

Expected: `All checks passed!` (si des fichiers préexistants échouent hors périmètre, ne corriger que les fichiers touchés).

- [ ] **Step 3: Frontend complet**

Run: `cd frontend && npm run typecheck && npm run lint && npm run test && npm run test:e2e -- e2e/cv.spec.ts`

Expected: PASS.

- [ ] **Step 4: Rebuild Docker**

Run: `cd /home/laura/WorkAI && docker compose up -d --build backend frontend`

Expected: `Image workai-backend Built`, `Image workai-frontend Built`, conteneurs `Started`.

- [ ] **Step 5: Vérifier antiword dans le conteneur**

Run: `cd /home/laura/WorkAI && docker compose exec -T backend sh -lc "command -v antiword"`

Expected: `/usr/bin/antiword`.

- [ ] **Step 6: Contrôle manuel**

- Ouvrir http://localhost:59124/cv.
- « Importer » → sélecteur affichant PDF/Word.
- Avec un CV ouvert, sélectionner un `.doc` → encart « Un CV est ouvert ».
- « Remplacer le CV courant » → contenu remplacé, modèle/couleur/titre conservés.
- « Créer un nouveau CV » → nouveau CV dans la liste.
- Export DOCX et bouton LinkedIn guidé toujours fonctionnels.

---

## Self-Review (effectuée)

- **Couverture spec** : §3 comportement import → Task 3 ; §4 extraction `.doc` → Task 1 ; §4 API/Docker → Task 2 ; §5 frontend → Task 3 ; §7 tests → intégrés à chaque tâche + Task 4.
- **Placeholders** : aucun TBD/TODO ; code complet fourni pour chaque étape.
- **Cohérence des types** : `pendingImport: { file: File } | null`, `runImport(file: File, mode: "new" | "replace")`, `_extract_doc(path: Path) -> list[ExtractedBlock]`, `IMPORT_EXTENSIONS` incluant `.doc` ; tous consommés exactement ainsi.
