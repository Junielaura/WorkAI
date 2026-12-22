# Raccourci lettre de motivation + traduction CV — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ajouter depuis la page CV un raccourci de création de lettre de motivation liée au CV/posté visé, et une traduction FR⇄EN non destructive produisant une copie du CV avec structure et mise en forme conservées.

**Architecture:** Backend — endpoint `POST /cv/resumes/{id}/translate` dans le module CV, réutilisant `get_llm_provider()` avec un nouveau mode JSON ; la traduction renvoie un `ResumeContent` structuré (non persisté) et le frontend crée la copie via l'endpoint existant `POST /cv/resumes`. Frontend — actions dans l'étape « Télécharger » de l'éditeur CV, modale d'aperçu avant création, et lecture de `?letter=` sur la page lettres.

**Tech Stack:** Python 3.12 / FastAPI / SQLAlchemy (SQLite en test, pytest), Next.js 14 / TypeScript, Playwright / Vitest, Ollama (`mistral`) avec provider `extractive` en test.

**Spec:** `docs/superpowers/specs/2026-12-16-cv-cover-letter-shortcut-translation-design.md`

## Global Constraints

- Aucun auto-application IA : traduction = aperçu puis confirmation ; lettre = corps généré par le bouton IA existant avec Utiliser/Ignorer.
- Provider `extractive`, provider en échec, complétion vide ou JSON invalide → `503 ai_unavailable`, jamais de contenu partiel inséré.
- Isolation utilisateur : CV étranger/inconnu → `404`. Même langue cible → `400`.
- La traduction ne persiste rien côté serveur ; le CV d'origine reste inchangé.
- Champs traduits vs conservés : voir spec §3.3 (prose/titres traduits ; identité, dates, entreprises/écoles/lieux, URLs, compétences, langues, certifications conservés).
- **Ne jamais commiter.**

Contrats partagés exacts :

```text
POST /api/v1/cv/resumes/{resume_id}/translate
  { target_language: "fr" | "en" }
  -> 200 { content: ResumeContent, provider: str, model: str }
  -> 404 | 400 | 503 { code: "ai_unavailable", message: "Le service d'IA est momentanément indisponible." }

POST /api/v1/cv/cover-letters
  { title, job_title, recipient_company, recipient_name, city, resume_id }
```

---

### Task 1: Backend — mode JSON du provider LLM

**Files:**
- Modify: `backend/app/ai/llm.py`
- Test: `backend/tests/test_cv_translate.py` (créé en Task 2 ; couverture indirecte)

**Interfaces:**
- Produces: `LLMProvider.chat(..., json_mode: bool = False)` sur `OllamaChatProvider` (ajoute `"format": "json"`) et `ExtractiveChatProvider` (paramètre ignoré).

- [ ] **Step 1: Étendre le Protocol et les deux providers**

Ajouter `json_mode: bool = False` à la signature `chat` du Protocol, de `OllamaChatProvider` et de `ExtractiveChatProvider`. Dans Ollama, après construction de `payload` : `if json_mode: payload["format"] = "json"`.

- [ ] **Step 2: Vérifier la non-régression**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cv_ai.py tests/test_assistant_copilot.py -q`
Expected: PASS (les appels existants n'utilisent pas `json_mode`).

---

### Task 2: Backend — traduction structurée + endpoint

**Files:**
- Modify: `backend/app/modules/cv/schemas.py` (TranslateRequest/TranslateResponse)
- Modify: `backend/app/modules/cv/ai_service.py` (`translate`, helpers `_translatable_view`, `_merge_translation`, `_parse_json_object`)
- Modify: `backend/app/modules/cv/router.py` (route translate)
- Create: `backend/tests/test_cv_translate.py`

**Interfaces:**
- Consumes: `LLMProvider.chat(..., json_mode=True, max_tokens=4000)`, `cv_service.get_resume`, `record_usage`.
- Produces: `ai_service.translate(db, user, resume_id, target_language) -> TranslateResponse` ; route `POST /resumes/{resume_id}/translate`.

- [ ] **Step 1: Écrire les tests (faux provider acceptant `json_mode`)**

`tests/test_cv_translate.py` :
```python
import json
from fastapi.testclient import TestClient
from app.ai.llm import ExtractiveChatProvider, LLMResult


class _FakeProvider:
    name = "fake"; model = "fake-1"
    def __init__(self, text: str, captured: list | None = None):
        self._text = text; self._captured = captured if captured is not None else []
    def chat(self, messages, *, context=None, max_tokens=None, json_mode=False):
        self._captured.append({"messages": messages, "max_tokens": max_tokens, "json_mode": json_mode})
        return LLMResult(text=self._text, provider="fake", model="fake-1",
                         prompt_tokens=10, completion_tokens=5, latency_ms=1)


def _headers(token): return {"Authorization": f"Bearer {token}"}
def _patch(monkeypatch, provider):
    monkeypatch.setattr("app.modules.cv.ai_service.get_llm_provider", lambda: provider)


def _create_resume(client, headers):
    res = client.post("/api/v1/cv/resumes", headers=headers, json={
        "title": "Mon CV", "language": "fr",
        "content": {
            "basics": {"first_name": "Marie", "last_name": "Dupont", "headline": "Data analyste"},
            "summary": "Analyste de données expérimentée.",
            "experiences": [{"title": "Analyste", "company": "Acme", "start_date": "2020-01",
                             "description": "Tableaux de bord BI.", "achievements": ["Rapports automatisés"]}],
            "skills": [{"name": "Python"}],
        },
    })
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_translate_success_keeps_proper_nouns(client: TestClient, register, monkeypatch):
    account = register(email="cv-tr-ok@example.com"); headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    translated = {
        "headline": "Data analyst",
        "summary": "Experienced data analyst.",
        "experiences": [{"title": "Analyst", "description": "BI dashboards.",
                         "achievements": ["Automated reports"]}],
    }
    captured = []
    _patch(monkeypatch, _FakeProvider(json.dumps(translated), captured))
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=headers, json={"target_language": "en"})
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["basics"]["headline"] == "Data analyst"
    assert content["summary"] == "Experienced data analyst."
    assert content["experiences"][0]["title"] == "Analyst"
    assert content["experiences"][0]["description"] == "BI dashboards."
    # conservés
    assert content["experiences"][0]["company"] == "Acme"
    assert content["experiences"][0]["start_date"] == "2020-01"
    assert content["skills"][0]["name"] == "Python"
    assert content["basics"]["first_name"] == "Marie"
    assert captured[0]["json_mode"] is True
    assert captured[0]["max_tokens"] == 4000
    # non persisté : le CV d'origine reste en fr
    original = client.get(f"/api/v1/cv/resumes/{resume_id}", headers=headers).json()
    assert original["language"] == "fr"
    assert original["content"]["summary"] == "Analyste de données expérimentée."


def test_translate_missing_field_falls_back(client: TestClient, register, monkeypatch):
    account = register(email="cv-tr-fallback@example.com"); headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider(json.dumps({"summary": "Experienced data analyst."})))
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=headers, json={"target_language": "en"})
    assert response.status_code == 200, response.text
    content = response.json()["content"]
    assert content["summary"] == "Experienced data analyst."
    assert content["experiences"][0]["description"] == "Tableaux de bord BI."


def test_translate_invalid_json_returns_503(client: TestClient, register, monkeypatch):
    account = register(email="cv-tr-json@example.com"); headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider("pas du json"))
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=headers, json={"target_language": "en"})
    assert response.status_code == 503, response.text
    assert response.json()["error"]["code"] == "ai_unavailable"


def test_translate_extractive_returns_503(client: TestClient, register, monkeypatch):
    account = register(email="cv-tr-extract@example.com"); headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, ExtractiveChatProvider())
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=headers, json={"target_language": "en"})
    assert response.status_code == 503, response.text


def test_translate_same_language_returns_400(client: TestClient, register, monkeypatch):
    account = register(email="cv-tr-same@example.com"); headers = _headers(account["access_token"])
    resume_id = _create_resume(client, headers)
    _patch(monkeypatch, _FakeProvider("{}"))
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=headers, json={"target_language": "fr"})
    assert response.status_code == 400, response.text


def test_translate_foreign_resume_returns_404(client: TestClient, register, monkeypatch):
    owner = register(email="cv-tr-owner@example.com"); stranger = register(email="cv-tr-stranger@example.com")
    resume_id = _create_resume(client, _headers(owner["access_token"]))
    _patch(monkeypatch, _FakeProvider("{}"))
    response = client.post(f"/api/v1/cv/resumes/{resume_id}/translate",
                           headers=_headers(stranger["access_token"]), json={"target_language": "en"})
    assert response.status_code == 404, response.text
```

- [ ] **Step 2: Lancer les tests pour vérifier l'échec**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cv_translate.py -q`
Expected: FAIL (route 404/405, attribut `translate` absent).

- [ ] **Step 3: Schémas**

Dans `schemas.py`, après `AiSuggestResponse` :
```python
class TranslateRequest(BaseModel):
    target_language: CvLanguage


class TranslateResponse(BaseModel):
    content: ResumeContent
    provider: str
    model: str
```

- [ ] **Step 4: Service de traduction**

Dans `ai_service.py` : imports `copy`, `AppError`, `TranslateResponse` ; puis :
```python
def _translatable_view(content: ResumeContent) -> dict[str, Any]:
    return {
        "headline": content.basics.headline,
        "summary": content.summary,
        "experiences": [
            {"title": e.title, "description": e.description,
             "achievements": list(e.achievements)}
            for e in content.experiences
        ],
        "education": [{"degree": d.degree, "description": d.description} for d in content.education],
        "qualities": list(content.qualities),
        "interests": [i.name for i in content.interests],
        "custom_sections": [
            {"title": s.title, "items": [
                {"title": it.title, "subtitle": it.subtitle, "description": it.description}
                for it in s.items]}
            for s in content.custom_sections
        ],
    }


def _parse_json_object(text: str) -> dict[str, Any]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("no JSON object")
        data = json.loads(text[start : end + 1])
    if not isinstance(data, dict):
        raise ValueError("JSON is not an object")
    return data


def _text(data: Any, key: str) -> str | None:
    if isinstance(data, dict):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _merge_translation(content: ResumeContent, translated: dict[str, Any]) -> ResumeContent:
    merged = content.model_copy(deep=True)
    if (v := _text(translated, "headline")): merged.basics.headline = v
    if (v := _text(translated, "summary")): merged.summary = v
    for exp, item in zip(merged.experiences, translated.get("experiences") or []):
        if (v := _text(item, "title")): exp.title = v
        if (v := _text(item, "description")): exp.description = v
        for idx, ach in enumerate(item.get("achievements") or [] if isinstance(item, dict) else []):
            if idx < len(exp.achievements) and isinstance(ach, str) and ach.strip():
                exp.achievements[idx] = ach.strip()
    for edu, item in zip(merged.education, translated.get("education") or []):
        if (v := _text(item, "degree")): edu.degree = v
        if (v := _text(item, "description")): edu.description = v
    for idx, value in enumerate(translated.get("qualities") or []):
        if idx < len(merged.qualities) and isinstance(value, str) and value.strip():
            merged.qualities[idx] = value.strip()
    for idx, value in enumerate(translated.get("interests") or []):
        if idx < len(merged.interests) and isinstance(value, str) and value.strip():
            merged.interests[idx].name = value.strip()
    for section, item in zip(merged.custom_sections, translated.get("custom_sections") or []):
        if (v := _text(item, "title")): section.title = v
        for sub, sub_item in zip(section.items, item.get("items") or [] if isinstance(item, dict) else []):
            if (v := _text(sub_item, "title")): sub.title = v
            if (v := _text(sub_item, "subtitle")): sub.subtitle = v
            if (v := _text(sub_item, "description")): sub.description = v
    return merged


def translate(db: Session, user: User, resume_id: uuid.UUID, target_language: str) -> TranslateResponse:
    resume = cv_service.get_resume(db, user_id=user.id, resume_id=resume_id)
    if resume.language == target_language:
        raise AppError("Ce CV est déjà dans cette langue.")
    content = ResumeContent.model_validate(resume.content or {})
    view = _translatable_view(content)
    langue = "anglais" if target_language == "en" else "français"
    system = (
        f"Tu es un traducteur professionnel. Traduis en {langue} uniquement le texte de l'objet JSON fourni. "
        "Conserve strictement la même structure et les mêmes clés. Ne traduis pas les noms propres, "
        "les noms d'entreprises, d'écoles, de lieux, les dates, les URLs, ni les noms de compétences, "
        "de langues ou de certifications. N'invente et n'ajoute aucun contenu. "
        "Réponds uniquement par un objet JSON valide, sans texte autour."
    )
    messages = [ChatMessage(role="system", content=system),
                ChatMessage(role="user", content=json.dumps(view, ensure_ascii=False))]
    try:
        result = get_llm_provider().chat(messages, json_mode=True, max_tokens=4000)
    except Exception:
        logger.exception("CV translation provider failure")
        raise ServiceUnavailableError(_UNAVAILABLE_MESSAGE) from None
    if result.provider == "extractive" or not result.text.strip():
        raise ServiceUnavailableError(_UNAVAILABLE_MESSAGE)
    try:
        translated = _parse_json_object(result.text)
    except (ValueError, json.JSONDecodeError):
        raise ServiceUnavailableError(_UNAVAILABLE_MESSAGE) from None
    merged = _merge_translation(content, translated)
    organization_id = cv_service.primary_organization_id(db, user.id)
    if organization_id is not None:
        record_usage(db, organization_id=organization_id, user_id=user.id,
                     operation="cv.translate", result=result)
        db.flush()
    return TranslateResponse(content=merged, provider=result.provider, model=result.model)
```
Ajouter `import uuid` et `import copy` si nécessaire (copy inutile avec `model_copy`).

- [ ] **Step 5: Route**

Dans `router.py` : importer `TranslateRequest, TranslateResponse` ; ajouter après `suggest_ai` :
```python
@router.post("/resumes/{resume_id}/translate", response_model=TranslateResponse)
def translate_resume(
    resume_id: uuid.UUID,
    payload: TranslateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TranslateResponse:
    return ai_service.translate(db, user, resume_id, payload.target_language)
```

- [ ] **Step 6: Lancer les tests**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cv_translate.py -q`
Expected: PASS.

- [ ] **Step 7: Suite CV complète**

Run: `cd backend && .venv/bin/python -m pytest tests/test_cv_ai.py tests/test_cv.py tests/test_cover_letters.py tests/test_cv_translate.py -q`
Expected: PASS.

---

### Task 3: Frontend — API de traduction

**Files:**
- Modify: `frontend/lib/cv-api.ts`

**Interfaces:**
- Produces: `cvApi.translate(id: string, target: CvLanguage): Promise<TranslateResult>` ; type `TranslateResult { content: ResumeContent; provider: string; model: string }`.

- [ ] **Step 1: Ajouter le type et la méthode**
```ts
export type TranslateResult = { content: ResumeContent; provider: string; model: string };
// dans cvApi :
translate(id: string, target: CvLanguage): Promise<TranslateResult> {
  return request<TranslateResult>(`/api/v1/cv/resumes/${id}/translate`, {
    method: "POST",
    body: { target_language: target },
  });
},
```

---

### Task 4: Frontend — actions « Traduire » et « Lettre de motivation » sur la page CV

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx`

**Interfaces:**
- Consumes: `cvApi.translate`, `coverLettersApi.create`, `resumePhotoBlob`, `uploadResumePhoto`, `useRouter`.
- Produces: deux boutons dans le panneau « Télécharger » (step 5), deux modales (traduction config + aperçu, lettre).

- [ ] **Step 1: Imports**

Ajouter `Mail` et `Languages` (ou `FileText`) à l'import lucide ; `import { useRouter } from "next/navigation";` ; `import { coverLettersApi } from "@/lib/cover-letter-api";` ; ajouter `TranslateResult`, `CvLanguage` aux imports de `@/lib/cv-api`.

- [ ] **Step 2: État**

```tsx
const router = useRouter();
const [letterOpen, setLetterOpen] = useState(false);
const [letterBusy, setLetterBusy] = useState(false);
const [letterForm, setLetterForm] = useState({
  job_title: "", recipient_company: "", recipient_name: "", city: "",
});
const [translateOpen, setTranslateOpen] = useState(false);
const [translateTarget, setTranslateTarget] = useState<CvLanguage>("en");
const [translateBusy, setTranslateBusy] = useState(false);
const [translatePreview, setTranslatePreview] = useState<TranslateResult | null>(null);
```

- [ ] **Step 3: Handlers**

```tsx
const openLetterModal = () => {
  if (!draft) return;
  setLetterForm({
    job_title: "", recipient_company: "", recipient_name: "",
    city: draft.content.basics.city || "",
  });
  setLetterOpen(true);
};

const createCoverLetter = async () => {
  if (!resume || !letterForm.job_title.trim()) return;
  clearMessages(); setLetterBusy(true);
  try {
    const created = await coverLettersApi.create({
      title: `Lettre de motivation – ${letterForm.job_title}`.slice(0, 120),
      job_title: letterForm.job_title.trim(),
      recipient_company: letterForm.recipient_company.trim(),
      recipient_name: letterForm.recipient_name.trim(),
      city: letterForm.city.trim(),
      resume_id: resume.id,
    });
    setLetterOpen(false);
    router.push(`/cover-letters?letter=${created.id}`);
  } catch (err) {
    setError(messageFor(err, "Création de la lettre impossible."));
  } finally { setLetterBusy(false); }
};

const openTranslate = () => {
  if (!draft) return;
  setTranslateTarget(draft.language === "fr" ? "en" : "fr");
  setTranslateOpen(true);
};

const runTranslate = async () => {
  if (!resume) return;
  clearMessages(); setTranslateBusy(true);
  try {
    const result = await cvApi.translate(resume.id, translateTarget);
    setTranslatePreview(result);
    setTranslateOpen(false);
  } catch (err) {
    setError(messageFor(err, "Le service d'IA est momentanément indisponible."));
  } finally { setTranslateBusy(false); }
};

const createTranslatedResume = async () => {
  if (!draft || !translatePreview) return;
  clearMessages(); setBusy(true);
  try {
    const created = await cvApi.create({
      title: `${draft.title} (${translateTarget.toUpperCase()})`.slice(0, 120),
      template_key: draft.template_key,
      accent_color: draft.accent_color,
      font_family: draft.font_family,
      font_size: draft.font_size,
      line_spacing: draft.line_spacing,
      language: translateTarget,
      content: translatePreview.content,
    });
    if (resume?.has_photo) {
      try {
        const blob = await resumePhotoBlob(resume.id);
        const type = blob.type || "image/png";
        const ext = type.split("/")[1] || "png";
        await uploadResumePhoto(created.id, new File([blob], `photo.${ext}`, { type }));
      } catch {
        // photo best-effort
      }
    }
    setTranslatePreview(null);
    selectCreated(created);
    setNotice(`Version ${translateTarget.toUpperCase()} créée.`);
  } catch (err) {
    setError(messageFor(err, "Création de la version traduite impossible."));
  } finally { setBusy(false); }
};
```

- [ ] **Step 4: Boutons dans le panneau « Télécharger » (step 5, après DOCX)**

```tsx
<Button variant="secondary" onClick={openLetterModal} disabled={!resume || busy}>
  <Mail className="h-4 w-4" />
  Lettre de motivation
</Button>
<Button variant="secondary" onClick={openTranslate} disabled={!resume || busy}>
  <Languages className="h-4 w-4" />
  Traduire
</Button>
```

- [ ] **Step 5: Modales (avant la fermeture `</div>` finale)**

Ajouter trois blocs sur le modèle de la modale `aiSuggestion` : (a) config traduction (select FR/EN + « Traduire »), (b) aperçu traduction (summary + compteurs + « Créer la version traduite »), (c) lettre (Poste visé requis, Entreprise, Destinataire, Ville, « Créer et ouvrir »).

- [ ] **Step 6: Typecheck / lint**

Run: `cd frontend && npm run typecheck && npm run lint`
Expected: PASS.

---

### Task 5: Frontend — ouverture `?letter=` sur la page lettres

**Files:**
- Modify: `frontend/app/(dashboard)/cover-letters/page.tsx`

**Interfaces:**
- Consumes: `useSearchParams` (`next/navigation`), `Suspense`.
- Produces: sélection de la lettre indiquée par `?letter=`, repli sur la première.

- [ ] **Step 1: Extraire le contenu et envelopper dans Suspense**

Renommer `export default function CoverLettersPage()` en `function CoverLettersPageContent()`, ajouter `const searchParams = useSearchParams(); const requestedId = searchParams.get("letter");` et, dans l'effet de chargement, choisir `const target = requestedId ? items.find((i) => i.id === requestedId) ?? items[0] : items[0];` puis `if (target) void openLetter(target.id);`. Ajouter la dépendance `requestedId`.

- [ ] **Step 2: Export avec Suspense**

```tsx
export default function CoverLettersPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <CoverLettersPageContent />
    </Suspense>
  );
}
```
Importer `Suspense` depuis `react`, `useSearchParams` depuis `next/navigation`.

- [ ] **Step 3: Typecheck**

Run: `cd frontend && npm run typecheck`
Expected: PASS.

---

### Task 6: Docs + vérification finale

**Files:**
- Modify: `docs/LIMITATIONS.md` (ligne 65)

- [ ] **Step 1: Corriger la limitation obsolète**

Remplacer la mention « Pas de lettre de motivation, éditeur drag&drop, réécriture IA… » pour retirer « lettre de motivation » et ajouter une note sur la traduction FR/EN (qualité LLM locale, aperçu obligatoire).

- [ ] **Step 2: Vérifications**

Run:
```bash
cd backend && .venv/bin/python -m pytest -q
cd ../frontend && npm run typecheck && npm run lint && npm test
```
Expected: PASS.

## Self-Review

- Spec §2 (raccourci lettre) → Task 4 + Task 5. §3 (traduction) → Tasks 1–4. §5 tests → Task 2 + vérifs Task 6. §3.3 champs → `_translatable_view`/`_merge_translation`. Limites/doc → Task 6.
- Pas de placeholder ; contrats et signatures cohérents (`translate`, `TranslateResult`, `json_mode`).
