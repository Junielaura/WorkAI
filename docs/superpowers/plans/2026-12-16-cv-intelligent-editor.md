# CV Intelligent Editor Implementation Plan

> **For agentic workers:** Use subagent-driven development. Execute tasks sequentially. Run tests after each task.

**Goal:** Implement all missing intelligent-CV-editor features (offer matching/ATS/audit, AI reliability, editor UX, history/share/collab, OCR/LinkedIn OAuth).

**Tech Stack:** FastAPI + SQLAlchemy + Alembic + pytest (backend), Next.js 14 + React 18 + Tailwind + Vitest (frontend).

## Global Constraints

- Preserve existing user scoping: resumes private to owner unless explicitly shared via collaborator/public token.
- Never break existing CV tests (`backend/tests/test_cv*.py`, `frontend/tests/cv-*.test.ts`).
- LLM calls stay provider-agnostic through `get_llm_provider()`; `extractive` provider is unavailable (503).
- New backend endpoints live under `/api/v1/cv` router (public share under `/api/v1/cv/public/{token}` without auth dependency).
- Migrations: revision `0016_cv_intelligence`, down_revision `0015_cover_letters`.
- Frontend tests run with `npx vitest run`; typecheck with `npx tsc --noEmit`; backend tests with `.venv/bin/python -m pytest`.

---

### Task 1: Backend data model + migration + job_description

**Files:**
- Modify: `backend/app/modules/cv/models.py`
- Modify: `backend/app/modules/cv/schemas.py`
- Modify: `backend/app/modules/cv/service.py`
- Modify: `backend/app/db/models.py`
- Create: `backend/alembic/versions/0016_cv_intelligence.py`
- Test: `backend/tests/test_cv_intelligence_model.py`

**Interfaces:**
- `Resume.job_description: Mapped[str] = mapped_column(Text, nullable=False, default="")`
- `Resume.share_token: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, index=True)`
- Models: `ResumeVersion(resume_id, created_by, label, source, snapshot)`, `ResumeComment(resume_id, author_id, section_key, body, resolved)`, `ResumeCollaborator(resume_id, user_id, role)` with `TimestampMixin`.
- Schemas: `ResumeCreate.job_description` (default "", max 10000), `ResumeUpdate.job_description` (optional), `ResumeOut.job_description`.
- `toDraft` on frontend later includes job_description.

**Acceptance:**
- Migration upgrade creates columns/tables/indexes and downgrade reverses.
- Creating/updating a resume persists `job_description`; `ResumeOut` returns it.
- Test via TestClient: POST resume with job_description, PATCH it, GET it.

---

### Task 2: Backend deterministic analysis (ATS / job match / audit)

**Files:**
- Create: `backend/app/modules/cv/analysis.py`
- Modify: `backend/app/modules/cv/schemas.py`
- Modify: `backend/app/modules/cv/router.py`
- Test: `backend/tests/test_cv_analysis.py`

**Interfaces:**
- `analyze_content(content: ResumeContent, *, job_description: str = "", language: str = "fr") -> AnalysisOut`
- Schemas:
  - `AnalysisRequest { content: ResumeContent; job_description: str = ""; language: CvLanguage = "fr" }`
  - `AnalysisCheck { id, label, status: Literal["pass","warn","fail"], weight: int, detail, suggestion }`
  - `KeywordMatch { matched: list[str]; missing: list[str]; coverage: float }`
  - `SpellingIssue { word: str; suggestion: str; context: str }`
  - `AnalysisOut { ats_score: int; job_match_score: int | None; checks: list[AnalysisCheck]; keywords: KeywordMatch | None; action_verbs: list[str]; weak_verbs: list[str]; quantified_count: int; quantified_ratio: float; date_issues: list[str]; missing_fields: list[str]; word_count: int; page_estimate: float; spelling_issues: list[SpellingIssue]; top_fixes: list[str] }`
- Route: `POST /api/v1/cv/analysis` (auth required) returns `AnalysisOut`.

**Rules:**
- Missing fields: first_name, last_name, email, phone, headline, summary, at least one experience, at least one skill.
- Weak verbs list FR/EN (`responsable de`, `chargé de`, `participé`, `aidé`, `managed`, `responsible for`, ...); strong action verbs counted in experiences.
- Quantified ratio: proportion of experience description/achievement lines containing a digit/%/€/$/metric word.
- Date issues: start > end, future start, end without start, current with end_date, overlapping/inconsistent ranges (basic detection), missing dates.
- Length: word_count; page_estimate ≈ words / 450 (min 1); warn if < 250 or > 900 words or > 2 pages.
- Spelling/typography heuristics: double spaces, repeated consecutive words, sentence start lowercase, trailing spaces, common typos map (fr/en) e.g. `developpeur→développeur`, `recu→reçu`, `experiance→expérience`, `teh→the`, `managment→management`, `responsability→responsibility`; context snippet around issue.
- ATS score 0–100 weighted from checks (identity/contact, summary, experience, skills, quantification, verbs, length, dates, spelling, structure/template-safe).
- Job match: extract keywords from job_description (normalized tokens len>=3, stopwords FR/EN removed, also bigrams), compare against resume corpus (basics, summary, experiences, skills, education, certifications, custom sections), case/accent-insensitive; `coverage = matched/total`; `job_match_score = round(coverage*100)`; None if empty job_description.
- `top_fixes`: up to 5 concrete suggestions from failing checks/missing keywords.

**Tests:** rich resume + job offer gives high score and matched keywords; empty resume gives low score + missing fields; weak verbs/quantified ratio/date issues/spelling issues detected; empty job_description -> `job_match_score is None`; endpoint requires auth and returns 200.

---

### Task 3: Backend AI reliability + new AI capabilities

**Files:**
- Create: `backend/app/modules/cv/ai_guard.py`
- Modify: `backend/app/modules/cv/ai_service.py`
- Modify: `backend/app/modules/cv/schemas.py`
- Modify: `backend/app/modules/cv/router.py`
- Test: `backend/tests/test_cv_ai_guard.py`, extend `backend/tests/test_cv_ai.py`

**Interfaces:**
- `ai_guard.grounding_warnings(generated: str, source_corpus: str) -> list[str]`:
  - Extract numeric tokens (`\d+(?:[.,]\d+)?%?`, currency/word-number metrics) from generated; flag any that do not appear in source corpus. Ignore years 1900–2100? Better: also allow dates present in source. Return human-readable French warnings naming invented values.
  - Extract invented proper-noun-like tokens? Skip to avoid false positives; numbers + percentages + currency sufficient. Also flag if generated length > 4x source length? Keep numbers requirement.
- `AiSuggestRequest.kind` extended with `"variants"`, `"experience_full"`.
- `AiSuggestResponse` extended: `variants: list[str] = []`, `description: str = ""`, `achievements: list[str] = []`, `warnings: list[str] = []`.
- For `variants`: prompt asks 3 numbered alternatives; parse into `variants` (list of 3 non-empty strings), `text` = first variant; still ground-check each; warnings aggregated.
- For `experience_full`: context has title/company/dates/basics; returns JSON `{"description": "...", "achievements": ["...", ...]}` parsed server-side; validate grounded; `text` = description.
- For all non-cover-letter kinds, call `grounding_warnings(result.text, source)` where source = current_text + JSON context (+ resume context for cover letter). If invented metrics detected in suggestions: add warnings; keep text (user decides via diff) — except rewrite below.
- `RewriteRequest { job_description: str = ""; sections: list[str] | None = None }`
- `RewriteResponse { content: ResumeContent; changes: list[RewriteChange]; warnings: list[str]; provider: str; model: str }`
- `RewriteChange { field: str; label: str; before: str; after: str }`
- `POST /cv/resumes/{resume_id}/rewrite`: loads user-scoped resume, builds translatable-like structured view for `basics.headline`, `summary`, `experiences[].description`, `.achievements[]` (and optionally custom sections), prompts LLM (json_mode=True, max_tokens=4000) to rewrite tailored to job_description (or current resume.job_description) without inventing facts; merge into deep copy preserving original when missing/empty; grounding check each changed text vs original resume corpus: if invented numeric token detected, revert that field to original and add warning; reject/503 if provider extractive/empty/invalid JSON/exception `ServiceUnavailableError`; meter usage `cv.rewrite` if org; return changes only where before != after.
- `CoachMessage { role: Literal["user","assistant"]; content: str }` (content max 4000)
- `CoachRequest { messages: list[CoachMessage] (max 20); resume_id: uuid.UUID | None; job_description: str = ""; language: CvLanguage = "fr" }`
- `CoachResponse { reply: str; provider: str; model: str }`
- `POST /cv/ai/coach`: if resume_id given, user-scoped load and include resume context + job_description (or resume.job_description); system prompt: career coach for CV, grounded facts, suggested concrete next edits; call provider; 503 on unavailability; return reply.

**Tests:** guard detects invented `+35 %` and does not flag numbers present in source; variants returns 3; experience_full returns description/achievements; rewrite preserves original on invented metric and returns changes/503 paths; coach returns reply/503; route auth + 404 other user's resume.

---

### Task 4: Backend versions, share/public, comments, collaborators

**Files:**
- Modify: `backend/app/modules/cv/service.py`
- Modify: `backend/app/modules/cv/schemas.py`
- Modify: `backend/app/modules/cv/router.py`
- Test: `backend/tests/test_cv_collaboration.py`

**Interfaces & routes:**
- Access helpers:
  - `get_resume(db, *, user_id, resume_id, allow_collaborator: bool = False, write: bool = False) -> Resume` (owner always; collaborator with role editor for write; viewer read).
  - list_resumes returns owned resumes (unchanged).
- Versions:
  - `GET /cv/resumes/{resume_id}/versions` → `list[ResumeVersionSummary]` (`id, label, source, created_at`)
  - `POST /cv/resumes/{resume_id}/versions` body `{label: str = ""}` → `ResumeVersionOut` (`id,label,source,created_at,snapshot: ResumeSnapshot`)
  - `GET /cv/resumes/{resume_id}/versions/{version_id}` → `ResumeVersionOut`
  - `POST /cv/resumes/{resume_id}/versions/{version_id}/restore` → `ResumeOut` (creates automatic safety version labelled "Avant restauration" of current state, then applies snapshot fields: title, template_key, accent_color, font_family, font_size, line_spacing, language, job_description, content, status).
  - `DELETE /cv/resumes/{resume_id}/versions/{version_id}` → 204.
  - Snapshot schema: fields above serialized; `source` values `"manual"`/`"restore"`/`"import"`/`"ai"`.
  - Auto-snapshot on rewrite? Frontend can call create version before applying; also `update_resume` when content changes? Keep explicit + restore safety + create version endpoint.
- Share:
  - `ShareState { enabled: bool; token: str | None }`
  - `GET /cv/resumes/{resume_id}/share` → ShareState
  - `POST /cv/resumes/{resume_id}/share` → ShareState (generate `secrets.token_urlsafe(24)` if absent)
  - `DELETE /cv/resumes/{resume_id}/share` → 204 (clear token)
  - Public (no auth dependency): `GET /cv/public/{token}` → `PublicResumeOut` (title, template_key, accent_color, font_family, font_size, line_spacing, language, content, has_photo, updated_at) ; 404 unknown token.
  - `GET /cv/public/{token}/photo` → FileResponse photo or 404.
- Comments (owner/editor/viewer can read/add; author or owner can edit/delete):
  - `GET /cv/resumes/{resume_id}/comments` → list[ResumeCommentOut] (includes author_name)
  - `POST /cv/resumes/{resume_id}/comments` body `{section_key: str = "", body: str}` → 201 ResumeCommentOut
  - `PATCH /cv/comments/{comment_id}` body `{body?: str, resolved?: bool}` → ResumeCommentOut
  - `DELETE /cv/comments/{comment_id}` → 204
- Collaborators (owner only manage; list accessible to owner + collaborators):
  - `GET /cv/resumes/{resume_id}/collaborators` → list[ResumeCollaboratorOut] (`id, user_id, email, full_name, role, created_at`)
  - `POST /cv/resumes/{resume_id}/collaborators` body `{email: str; role: Literal["editor","viewer"] = "editor"}` → 201 ResumeCollaboratorOut; 404 if user email unknown; 409 if owner/self or duplicate.
  - `DELETE /cv/resumes/{resume_id}/collaborators/{user_id}` → 204.
- Use `allow_collaborator=True, write=True` on read_resume/update_resume/export/photo? At minimum read/update/export/photo and analysis? Keep delete/duplicate/share/versions/restore owner-only except collaborators can read versions? Keep owner-only management; collaborators can GET resume, PATCH resume, GET photo/export, comments. Public no auth.

**Tests:** version create/list/restore/delete + 404 isolation; share token generate -> public GET works without auth -> revoke -> 404; comments CRUD; collaborator add by email -> second user can GET/PATCH and gets 403 trying to manage share/delete? viewer cannot PATCH (403), editor can; unknown email 404.

---

### Task 5: Backend OCR images + LinkedIn OAuth

**Files:**
- Modify: `backend/app/services/extraction.py`
- Modify: `backend/app/modules/cv/router.py`
- Modify: `backend/app/core/config.py`
- Modify: `.env.example`
- Test: extend `backend/tests/test_cv_import.py`, create `backend/tests/test_cv_linkedin_oauth.py`

**Interfaces:**
- `IMPORT_EXTENSIONS` add `.png`, `.jpg`, `.jpeg`; update error message.
- `extraction._extract_image(path)`: open with fitz, OCR page via `_ocr_pdf_page`; if OCR empty: raise `UnsupportedMediaTypeError("OCR indisponible pour ce fichier image. Installez Tesseract ou importez un PDF/DOCX texte.")`; if tesseract missing (`shutil.which("tesseract") is None`) same explicit error before OCR.
- PDF scanned with no OCR result: router/parse already yields warnings; ensure import returns warning if no blocks/text (check `parse_resume` warnings) — add warning "Aucun texte détecté (OCR indisponible ou document vide)." if result has empty content and no warnings.
- Config: `LINKEDIN_CLIENT_ID: str = ""`, `LINKEDIN_CLIENT_SECRET: str = ""`, `LINKEDIN_REDIRECT_URI: str = "http://localhost:3000/cv/linkedin/callback"`.
- Schemas:
  - `LinkedInAuthorizeOut { configured: bool; authorize_url: str | None }`
  - `LinkedInCallbackRequest { code: str; redirect_uri: str | None = None }`
- Routes:
  - `GET /cv/import/linkedin/authorize` (auth) → if client_id/secret empty: `{configured: False, authorize_url: None}`; else build `https://www.linkedin.com/oauth/v2/authorization?...response_type=code&client_id=...&redirect_uri=...&scope=openid%20profile%20email&state=...`.
  - `POST /cv/import/linkedin/callback` (auth) → if not configured 503 AppError("LinkedIn OAuth n'est pas configuré."); POST to `https://www.linkedin.com/oauth/v2/accessToken` with form data client_id/client_secret/code/grant_type=authorization_code/redirect_uri; GET `https://api.linkedin.com/v2/userinfo` Bearer token; map `given_name/last_name/name/email/picture` into `ImportResult` (basics first_name, last_name, email, headline from name if no headline; warning that experiences/education must be completed or import PDF). On token/profile failure → AppError 400/502 with clear message. Use `httpx` module-level client (mockable with monkeypatch `httpx.Client`/`httpx.post`/`httpx.get`; pick `httpx.Client` and tests monkeypatch). Keep existing `/cv/import/linkedin` pdf_required behavior unchanged.
  - Return type for callback: `ImportResult` (photo base64 omitted unless picture fetch implemented; fetching picture best-effort with timeout, base64 + extension if content-type image/* and <= 2MB).

**Tests:** image import with OCR mocked (`_ocr_pdf_page` returns text) parses content; without tesseract/binary mocked None returns 415 explicit; LinkedIn authorize unconfigured returns configured False; configured returns URL with client_id/state; callback mocks httpx client responses and returns basics; failure returns error.

---

### Task 6: Frontend API client + pure helpers

**Files:**
- Modify: `frontend/lib/cv-api.ts`
- Create: `frontend/lib/cv-editor-helpers.ts`
- Test: `frontend/tests/cv-intelligence-helpers.test.ts`

**Interfaces:**
- Types matching backend: `AnalysisCheck`, `KeywordMatch`, `SpellingIssue`, `AnalysisResult`, `AnalysisRequest`; `RewriteChange`, `RewriteResult`; `CoachMessage`, `CoachPayload`, `CoachResult`; `ResumeVersionSummary`, `ResumeVersion`, `ResumeSnapshot`; `ShareState`; `PublicResume`; `ResumeComment`; `ResumeCollaborator`; `LinkedInAuthorizeResult`; extend `Resume`/`ResumeDraft` with `job_description: string`; extend `AiSuggestKind` with `"variants" | "experience_full"`; extend `AiSuggestResult` with `variants?: string[]; description?: string; achievements?: string[]; warnings?: string[]`.
- cvApi methods:
  - `analyze(payload)`, `rewrite(id, payload)`, `coach(payload)`
  - `listVersions(id)`, `createVersion(id, label)`, `getVersion(id, versionId)`, `restoreVersion(id, versionId)`, `deleteVersion(id, versionId)`
  - `getShare(id)`, `enableShare(id)`, `disableShare(id)`
  - `publicResume(token)` using `request<PublicResume>(..., { auth: false })`; `publicResumePhotoBlob(token)` using fetch `${API_URL}/api/v1/cv/public/${token}/photo` without auth; `API_URL` import from `@/lib/api`.
  - `listComments(id)`, `createComment(id, payload)`, `updateComment(commentId, payload)`, `deleteComment(commentId)`
  - `listCollaborators(id)`, `addCollaborator(id, payload)`, `removeCollaborator(id, userId)`
  - `linkedinAuthorize()`, `linkedinCallback(code, redirectUri?)`
- Helpers in `cv-editor-helpers.ts`:
  - `reorderItems<T>(items: T[], from: number, to: number): T[]` (immutable, clamp, no-op on invalid/same)
  - `createHistory<T>(initial: T): HistoryState<T>` / `pushHistory(state, next)` / `undoHistory(state)` / `redoHistory(state)` with `{past, present, future}` and max 50 entries; returns same/unchanged semantics.
  - `diffLines(before: string, after: string): DiffPart[]` where `DiffPart = { type: "same" | "added" | "removed"; text: string }` (line-based LCS, simple DP), used by suggestion/rewrite modals.
  - `formatRelativeTime(iso: string, locale?: "fr"|"en"): string` maybe optional; skip if not needed.
- Tests cover reorder bounds, history undo/redo/cap, diffLines add/remove/same.

---

### Task 7: Frontend intelligent components

**Files (create):**
- `frontend/components/cv/job-analysis-panel.tsx`
- `frontend/components/cv/suggestion-diff-modal.tsx`
- `frontend/components/cv/rewrite-modal.tsx`
- `frontend/components/cv/coach-panel.tsx`
- `frontend/components/cv/history-panel.tsx`
- `frontend/components/cv/share-panel.tsx`
- `frontend/components/cv/comments-panel.tsx`
- Test: `frontend/tests/cv-components.test.tsx`? Vitest env is node, no jsdom; avoid React tests. Extract pure rendering-data helpers if needed or skip component unit tests; typecheck covers. Could add pure helpers tests only.

**Props/contracts:**
- `JobAnalysisPanel`: `{ jobDescription, onJobDescriptionChange, onAnalyze, busy, analysis: AnalysisResult | null, onAddMissingSkills?: (skills: string[]) => void }`. Shows textarea "Offre cible", button "Analyser l'offre", ATS score & job match progress bars, keyword badges matched/missing + "Ajouter les mots-clés manquants" button, checks list with status colors, audit details (verbs, quantification, dates, missing fields, length, spelling issues), top fixes. Uses existing `Card`, `Button`, `Badge`, `Progress` etc.
- `SuggestionDiffModal`: `{ original: string; suggestion: AiSuggestResult; busyVariants?: boolean; onRequestVariants?: () => void; onApply: (text: string) => void; onClose: () => void; onRegenerate?: () => void }`. Displays warnings, diff via `diffLines`, variants radio when `suggestion.variants?.length`, if `description/achievements` present show both and apply callback gets combined? Better `onApplyExperience?: (description: string, achievements: string[]) => void`; props include optional `onApplyExperience`. Buttons Ignorer / Utiliser.
- `RewriteModal`: `{ originalContent: ResumeContent; result: RewriteResult | null; busy: boolean; onClose: () => void; onApply: (content: ResumeContent) => void }`. Shows changes with before/after diff and per-change checkboxes (accepted by default), warnings, "Appliquer la sélection" constructs merged content by applying chosen field paths or simpler: since backend returns full content, let user accept/reject each change by reverting rejected paths onto result.content using field path (changes carry `field` path like `summary`, `experiences[0].description`; need helper `applyChangeSelection(original, rewritten, selectedFields)`). Add helper in helpers with tests. Handle `achievements` arrays? Backend changes for achievements could be one change per experience with joined text or per item field like `experiences[0].achievements` serialized with `\n`. Keep field path semantics documented in backend: for arrays use `experiences[{i}].achievements` with joined newline text; frontend helper supports. Maybe simpler backend emits changes with field path for strings only: headline, summary, each experience description, and each achievement as `experiences[i].achievements[j]`. Then helper can apply. Let's mandate backend changes granular string fields: `basics.headline`, `summary`, `experiences[i].description`, `experiences[i].achievements[j]`. Frontend `applyRewriteSelection(original, rewritten, selected: string[])` reads paths and returns merged content. Add tests.
- `CoachPanel`: `{ resumeId, jobDescription, language, onClose? }` or embedded panel; maintains messages state, input, calls `cvApi.coach` with messages + resumeId + jobDescription + language, shows conversation, error, loading. Pure presentational + fetch.
- `HistoryPanel`: props `{ resumeId, current: ResumeDraft, onRestore: (resume: Resume) => void }`; loads versions, create snapshot with label, preview? restore/delete; uses cvApi.
- `SharePanel`: props `{ resumeId, onNotice? }`; loads share + collaborators; enable/copy (navigator.clipboard) / revoke; add collaborator email+role; remove; link `${window.location.origin}/cv/public/${token}`.
- `CommentsPanel`: props `{ resumeId, sectionOptions: {key,label}[], currentSection?: string }`; loads comments, create with section, resolve toggle, delete; display author/time.
- All components `"use client"` where needed, Tailwind existing design tokens.

**Acceptance:** components compile with `npx tsc --noEmit`; no placeholder TODO; accessible labels.

---

### Task 8: Frontend page integration — editor UX + job/AI

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx`
- Modify: `frontend/lib/cv-api.ts` if needed (`toDraft` includes job_description; page draft type)
- Test: helpers tests + typecheck; update `frontend/e2e/cv.spec.ts` only if selectors break (avoid breaking).

**Integration:**
- Extend `ResumeDraft` with `job_description`; `toDraft` copies; autosave PATCH sends it.
- Add step tab/panel or sidebar: use new step? Existing 5 steps fixed; add a new step 6? `CV_STEPS` add `{key:6,label:"IA & Offre"}`? Simpler: add collapsible panels above/below preview in step 2/5, or add step 5 includes panels. Requirement is functionality not layout. Add a dedicated section "Intelligence & offre" visible in editor (e.g., in step 2 after basics or a toggle panel) containing JobAnalysisPanel, CoachPanel, HistoryPanel, SharePanel, CommentsPanel; ensure accessible on all steps via tab? We can add a sixth step `6 - Intelligence` to CV_STEPS with key 6, update CvStep/storage/step nav "Étape X sur 6". Include JobAnalysisPanel + CoachPanel in step 6, plus history/share/comments panels. Also job textarea persisted.
- Undo/redo: integrate `useRef` history of `draft` (or content) with `pushHistory`; on updateContent/updateBasics etc push; avoid pushing on load/save; buttons in editor toolbar + Ctrl/Cmd+Z / Shift+Ctrl/Cmd+Z keyboard listener; max 50.
- Drag & drop: sections list drag handle using `reorderItems` on `section_order` within zone (validate same zone? simply reorder full order then preserve zone? Use resolveSectionKeys order; drop within same zone updates full order by moving section key to target index among visible same-zone keys). Repeat items (experiences, education, skills, languages, certifications, interests, qualities, custom sections) draggable rows with onDragStart/onDragOver/onDrop reorder using `reorderItems`; include GripVertical icon.
- AI:
  - Replace suggestion flow: `requestSuggestion` stores `{original, result, apply, applyExperience?}` and opens SuggestionDiffModal; support variants button calling same kind `"variants"` with same payload, experience_full button on experience (generates description+achievements) — add buttons/actions.
  - Global rewrite: button "Réécrire avec l'IA" opens RewriteModal; calls `cvApi.rewrite(resume.id, {job_description: draft.job_description})`; on apply update content + create version snapshot before apply (best-effort).
  - Coach integrated via CoachPanel.
  - Suggestion apply no longer direct; modal shows diff + warnings.
- Import: accept image extensions in file input/accept attr and wording; LinkedIn OAuth button: on click `cvApi.linkedinAuthorize()`; if configured redirect `window.location.href = authorize_url`, else fallback to existing PDF instructions/url input. Handle callback? OAuth redirect returns to frontend; implement simple callback page? Better in modal: since OAuth redirects away, add `frontend/app/(dashboard)/cv/linkedin/callback/page.tsx` that reads `code`/`state` from query, calls `cvApi.linkedinCallback(code)` and stores result? Cross-page state is complex. Alternative: use popup window (`window.open(authorize_url, "_blank")`) and callback page posts result to opener via `window.opener.postMessage`; or simpler: use redirect with localStorage storing prefill result then `/cv` picks it up. Implement callback page that calls callback API with auth session, writes parsed content to localStorage key `cv-linkedin-import`, redirects to `/cv`; page on mount checks localStorage and opens import review with parsed content. That's functional. Need add page file.

---

### Task 9: Frontend page integration — history/share/collab/comments + public page

**Files:**
- Modify: `frontend/app/(dashboard)/cv/page.tsx`
- Create: `frontend/app/cv/public/[token]/page.tsx`
- Create: `frontend/app/(dashboard)/cv/linkedin/callback/page.tsx` (could be done in Task 8)
- Update `frontend/lib/nav.ts`? public page outside dashboard no nav needed.
- Update `docs/LIMITATIONS.md`, `docs/API.md` maybe.

**Integration:**
- In step 6 (Intelligence) include HistoryPanel (restore calls `openResume`/updates draft), SharePanel, CommentsPanel with section labels.
- Public page: client component fetching `cvApi.publicResume(token)` (no auth), loading/error states, render `ResumePreview` with style fields + public photo blob URL via `cvApi.publicResumePhotoBlob` if has_photo; header with candidate name and "CV partagé"; responsive centered paper.
- Ensure public page does not require dashboard AppShell/auth.

---

### Task 10: Verification & docs

- Run backend full CV tests + new tests; run `npx vitest run`; `npx tsc --noEmit`; `npx next lint` if configured; backend `ruff check app/modules/cv app/services/extraction.py app/core/config.py`.
- Update `docs/LIMITATIONS.md` CV section reflecting new capabilities/limits (OCR requires Tesseract, LinkedIn OAuth needs config, AI local).
- Update `docs/API.md` if it documents CV endpoints (brief).
- Fix any failures; final code review via subagent.
