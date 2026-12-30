"use client";

import {
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Download,
  Eye,
  EyeOff,
  FileDown,
  FileUser,
  GripVertical,
  ImagePlus,
  Languages,
  LayoutTemplate,
  Linkedin,
  Loader2,
  Mail,
  Plus,
  Redo2,
  Sparkles,
  Trash2,
  Undo2,
  Upload,
  X,
} from "lucide-react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import {
  type DragEvent as RDragEvent,
  type ReactNode,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { CoachPanel } from "@/components/cv/coach-panel";
import { CommentsPanel } from "@/components/cv/comments-panel";
import { HistoryPanel } from "@/components/cv/history-panel";
import { JobAnalysisPanel } from "@/components/cv/job-analysis-panel";
import { RewriteModal } from "@/components/cv/rewrite-modal";
import { SharePanel } from "@/components/cv/share-panel";
import { SuggestionDiffModal } from "@/components/cv/suggestion-diff-modal";
import { ResumePreview } from "@/components/cv/resume-preview";
import { TemplateThumbnail } from "@/components/cv/template-thumbnail";
import {
  ActionChip,
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Label,
  RichTextEditor,
  Skeleton,
} from "@/components/ui";
import { ApiError } from "@/lib/api";
import {
  OPTIONAL_BASICS_FIELDS,
  type OptionalBasicsField,
  visibleOptionalBasicsFields,
} from "@/lib/cv-basics-fields";
import {
  cvApi,
  exportResumeBlob,
  importLinkedInProfile,
  importResumeFile,
  resumePhotoBlob,
  uploadResumePhoto,
  type AiSuggestPayload,
  type CvExportFormat,
  type CvLanguage,
  type AnalysisResult,
  type AiSuggestResult,
  type CvSectionKey,
  type CvTemplate,
  type CvTemplateKey,
  type LinkedInAuthorizeResult,
  type Resume,
  type ResumeBasics,
  type ResumeCertification,
  type ResumeContent,
  type ResumeCreatePayload,
  type ResumeDraft,
  type ResumeEducation,
  type ResumeExperience,
  type ResumeInterest,
  type ResumeLanguage,
  type ResumeSkill,
  type ResumeSummary,
  type RewriteResult,
  type ShareState,
  type TranslateResult,
  type ResumeCustomSection,
} from "@/lib/cv-api";
import { coverLettersApi } from "@/lib/cover-letter-api";
import {
  ACCENT_PRESETS,
  CV_FAMILIES,
  CV_TEMPLATES,
  FONT_OPTIONS,
  FONT_SIZE_OPTIONS,
  LANGUAGE_OPTIONS,
  LINE_SPACING_OPTIONS,
  SECTION_ZONES,
  cvLabels,
  moveItem,
  resolveSectionKeys,
  emptyCertification,
  emptyCustomSection,
  emptyEducation,
  emptyExperience,
  emptyInterest,
  emptyLanguage,
  emptyResumeContent,
  emptySkill,
  fontCss,
  resumeFilledSections,
  slugify,
  suggestResumeTitle,
  templateMeta,
} from "@/lib/cv-templates";
import { richTextToPlainText } from "@/lib/rich-text";
import {
  createHistory,
  parseStoredLinkedInImport,
  pushHistory,
  redoHistory,
  reorderCustomSectionItems,
  reorderItems,
  reorderSectionKey,
  shouldHandleUndoShortcut,
  undoHistory,
  type HistoryState,
} from "@/lib/cv-editor-helpers";
import { createSaveCoordinator, type SaveJob } from "@/lib/cv-save-coordinator";
import { CV_EXAMPLES, type CvExample } from "@/lib/cv-examples";
import { readLastResumeId, rememberResumeId, resolveCvResumeId } from "@/lib/cv-workspace";
import { buildExperiencePatch } from "@/lib/cv-editor-helpers";
import { cn, formatDate } from "@/lib/utils";

const selectClass =
  "h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground outline-none focus-visible:ring-2 focus-visible:ring-blue";
const textareaClass =
  "w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  return fallback;
}

function toDraft(resume: Resume): ResumeDraft {
  return {
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    font_family: resume.font_family,
    font_size: resume.font_size,
    line_spacing: resume.line_spacing,
    language: resume.language,
    job_description: resume.job_description ?? "",
    content: {
      ...resume.content,
      section_order: Array.isArray(resume.content.section_order)
        ? resume.content.section_order
        : [],
      hidden_sections: Array.isArray(resume.content.hidden_sections)
        ? resume.content.hidden_sections
        : [],
    },
  };
}

function summaryOf(resume: Resume): ResumeSummary {
  return {
    id: resume.id,
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    status: resume.status,
    has_photo: resume.has_photo,
    updated_at: resume.updated_at,
  };
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  URL.revokeObjectURL(url);
}

function Field({
  label,
  children,
  className,
}: {
  label: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("space-y-1.5", className)}>
      <Label>{label}</Label>
      {children}
    </div>
  );
}

function OptionalBasicsFields({
  basics,
  onChange,
}: {
  basics: ResumeBasics;
  onChange: (patch: Partial<ResumeBasics>) => void;
}) {
  const [openedFields, setOpenedFields] = useState<OptionalBasicsField[]>([]);
  const [focusField, setFocusField] = useState<OptionalBasicsField | null>(null);
  const inputRefs = useRef<
    Partial<Record<OptionalBasicsField, HTMLInputElement | null>>
  >({});

  useEffect(() => {
    if (!focusField) return;
    inputRefs.current[focusField]?.focus();
    setFocusField(null);
  }, [focusField]);

  const revealField = (key: OptionalBasicsField) => {
    setOpenedFields((current) =>
      current.includes(key) ? current : [...current, key],
    );
    setFocusField(key);
  };

  const removeField = (key: OptionalBasicsField) => {
    onChange({ [key]: "" } as Partial<ResumeBasics>);
    setOpenedFields((current) => current.filter((item) => item !== key));
  };

  const visibleKeys = visibleOptionalBasicsFields(basics, openedFields);
  const visibleFields = OPTIONAL_BASICS_FIELDS.filter(({ key }) =>
    visibleKeys.includes(key),
  );
  const hiddenFields = OPTIONAL_BASICS_FIELDS.filter(
    ({ key }) => !visibleKeys.includes(key),
  );

  return (
    <div className="space-y-3">
      {visibleFields.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {visibleFields.map((field) => (
            <Field key={field.key} label={field.label}>
              <div className="flex flex-col items-start gap-1.5">
                <Input
                  ref={(node) => {
                    inputRefs.current[field.key] = node;
                  }}
                  aria-label={field.label}
                  value={basics[field.key] ?? ""}
                  onChange={(event) =>
                    onChange({
                      [field.key]: event.target.value,
                    } as Partial<ResumeBasics>)
                  }
                  placeholder={field.placeholder}
                />
                <ActionChip
                  aria-label={`Retirer ${field.label}`}
                  className="h-7 border-solid hover:border-danger hover:text-danger"
                  icon={<X aria-hidden="true" className="h-3 w-3" />}
                  onClick={() => removeField(field.key)}
                >
                  Retirer
                </ActionChip>
              </div>
            </Field>
          ))}
        </div>
      ) : null}
      {hiddenFields.length > 0 ? (
        <div className="flex flex-wrap items-center gap-2">
          {hiddenFields.map((field) => (
            <ActionChip
              key={field.key}
              aria-label={`Ajouter ${field.label}`}
              onClick={() => revealField(field.key)}
            >
              Ajouter {field.label}
            </ActionChip>
          ))}
        </div>
      ) : null}
    </div>
  );
}

const MONTH_OPTIONS: { value: string; label: string }[] = [
  { value: "01", label: "Janvier" },
  { value: "02", label: "Février" },
  { value: "03", label: "Mars" },
  { value: "04", label: "Avril" },
  { value: "05", label: "Mai" },
  { value: "06", label: "Juin" },
  { value: "07", label: "Juillet" },
  { value: "08", label: "Août" },
  { value: "09", label: "Septembre" },
  { value: "10", label: "Octobre" },
  { value: "11", label: "Novembre" },
  { value: "12", label: "Décembre" },
];

const YEAR_OPTIONS: number[] = Array.from({ length: 2035 - 1950 + 1 }, (_, i) => 2035 - i);

function joinYearMonth(year: string, month: string): string | null {
  if (!year) return null;
  return month ? `${year}-${month}` : year;
}

function YearMonthPicker({
  label,
  value,
  onChange,
  disabled = false,
}: {
  label: string;
  value: string | null;
  onChange: (value: string | null) => void;
  disabled?: boolean;
}) {
  const year = value && /^\d{4}/.test(value) ? value.slice(0, 4) : "";
  const month = value && value.length >= 7 ? value.slice(5, 7) : "";
  const day = value && value.length === 10 ? value.slice(8, 10) : "";
  const withDay = (yearMonth: string | null) =>
    day && yearMonth && yearMonth.length === 7 ? `${yearMonth}-${day}` : yearMonth;
  return (
    <div className="flex items-center gap-2">
      <select
        aria-label={`${label} — mois`}
        className={cn(selectClass, "flex-1")}
        value={month}
        disabled={disabled || !year}
        onChange={(event) => onChange(withDay(joinYearMonth(year, event.target.value)))}
      >
        <option value="">Mois</option>
        {MONTH_OPTIONS.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
      <select
        aria-label={`${label} — année`}
        className={cn(selectClass, "w-[45%] shrink-0")}
        value={year}
        disabled={disabled}
        onChange={(event) => onChange(withDay(joinYearMonth(event.target.value, month)))}
      >
        <option value="">Année</option>
        {YEAR_OPTIONS.map((option) => (
          <option key={option} value={option}>
            {option}
          </option>
        ))}
      </select>
    </div>
  );
}

function Panel({
  title,
  description,
  count,
  children,
  defaultOpen = true,
}: {
  title: string;
  description?: string;
  count?: number;
  children: ReactNode;
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <Card className="overflow-hidden">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center justify-between gap-3 p-5 text-left"
      >
        <div>
          <p className="text-sm font-semibold text-foreground">{title}</p>
          {description ? <p className="mt-0.5 text-xs text-muted">{description}</p> : null}
        </div>
        <div className="flex items-center gap-2">
          {count && count > 0 ? <Badge variant="blue">{count}</Badge> : null}
          {open ? (
            <ChevronUp className="h-4 w-4 text-muted" />
          ) : (
            <ChevronDown className="h-4 w-4 text-muted" />
          )}
        </div>
      </button>
      {open ? <div className="space-y-4 border-t border-border p-5">{children}</div> : null}
    </Card>
  );
}

function MoveButtons({
  noun,
  onMove,
  canMoveUp = true,
  canMoveDown = true,
}: {
  noun: string;
  onMove: (dir: -1 | 1) => void;
  canMoveUp?: boolean;
  canMoveDown?: boolean;
}) {
  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onMove(-1)}
        disabled={!canMoveUp}
        aria-label={`Monter ${noun}`}
      >
        <ChevronUp className="h-4 w-4" />
      </Button>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => onMove(1)}
        disabled={!canMoveDown}
        aria-label={`Descendre ${noun}`}
      >
        <ChevronDown className="h-4 w-4" />
      </Button>
    </>
  );
}

function AiSuggestionButton({
  label,
  disabled = false,
  busy = false,
  onClick,
}: {
  label: string;
  disabled?: boolean;
  busy?: boolean;
  onClick: () => void;
}) {
  return (
    <Button
      variant="secondary"
      size="sm"
      onClick={onClick}
      disabled={disabled || busy}
      aria-label={label}
    >
      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
      Suggestion IA
    </Button>
  );
}

function RepeatItem({
  title,
  onRemove,
  onMove,
  moveNoun,
  canMoveUp,
  canMoveDown,
  children,
  dragHandlers,
  dragIndex,
}: {
  title: string;
  onRemove: () => void;
  onMove?: (dir: -1 | 1) => void;
  moveNoun?: string;
  canMoveUp?: boolean;
  canMoveDown?: boolean;
  children: ReactNode;
  dragHandlers?: {
    draggable: boolean;
    onDragStart: (event: RDragEvent) => void;
    onDragOver: (event: RDragEvent) => void;
    onDrop: (event: RDragEvent) => void;
  };
  dragIndex?: number;
}) {
  return (
    <div
      className="space-y-3 rounded-lg border border-border bg-background/40 p-4"
      {...(dragHandlers ?? {})}
      data-repeat-index={dragIndex}
    >
      <div className="flex items-center justify-between">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted">{title}</p>
        <div className="flex items-center gap-1">
          {onMove ? (
            <MoveButtons
              noun={moveNoun ?? title}
              onMove={onMove}
              canMoveUp={canMoveUp}
              canMoveDown={canMoveDown}
            />
          ) : null}
          <Button variant="ghost" size="sm" onClick={onRemove} aria-label={`Supprimer ${title}`}>
            <Trash2 className="h-4 w-4" />
          </Button>
        </div>
      </div>
      {children}
    </div>
  );
}



const CV_STEPS = [
  { key: 1, label: "Modèle" },
  { key: 2, label: "Informations" },
  { key: 3, label: "Expériences" },
  { key: 4, label: "Design" },
  { key: 5, label: "Télécharger" },
  { key: 6, label: "IA & Offre" },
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

export default function CvPage() {
  const [summaries, setSummaries] = useState<ResumeSummary[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [resume, setResume] = useState<Resume | null>(null);
  const [draft, setDraft] = useState<ResumeDraft | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [photoVersion, setPhotoVersion] = useState(0);
  const [importOpen, setImportOpen] = useState(false);
  const [examplesOpen, setExamplesOpen] = useState(false);
  const [linkedinUrl, setLinkedinUrl] = useState("");
  const [linkedinTips, setLinkedinTips] = useState<string | null>(null);
  const [importWarnings, setImportWarnings] = useState<string[]>([]);
  const [importStep, setImportStep] = useState<"drop" | "extracting" | "review" | "done">("drop");
  const [parsedContent, setParsedContent] = useState<ResumeContent | null>(null);
  const [parsedPhoto, setParsedPhoto] = useState<{ base64: string; extension: string } | null>(null);
  const [importDragActive, setImportDragActive] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [step, setStep] = useState<CvStep>(2);
  const [letterOpen, setLetterOpen] = useState(false);
  const [letterBusy, setLetterBusy] = useState(false);
  const [letterForm, setLetterForm] = useState({
    job_title: "",
    recipient_company: "",
    recipient_name: "",
    city: "",
  });
  const [translateOpen, setTranslateOpen] = useState(false);
  const [translateTarget, setTranslateTarget] = useState<CvLanguage>("en");
  const [translateBusy, setTranslateBusy] = useState(false);
  const [translatePreview, setTranslatePreview] = useState<TranslateResult | null>(null);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [analysisBusy, setAnalysisBusy] = useState(false);
  const [pendingSuggestion, setPendingSuggestion] = useState<{
    original: string;
    payload: AiSuggestPayload;
    result: AiSuggestResult;
    apply: (text: string) => void;
    applyExperience?: (patch: { description?: string; achievements?: string[] } | null) => void;
  } | null>(null);
  const [rewriteResult, setRewriteResult] = useState<RewriteResult | null>(null);
  const [rewriteBusy, setRewriteBusy] = useState(false);
  const [linkedinAuthorize, setLinkedinAuthorize] = useState<LinkedInAuthorizeResult | null>(
    null,
  );

  const router = useRouter();

  const loadedRef = useRef<string | null>(null);
  const lastSavedRef = useRef<string | null>(null);
  const importInputRef = useRef<HTMLInputElement | null>(null);
  const photoInputRef = useRef<HTMLInputElement | null>(null);
  const draftRef = useRef<ResumeDraft | null>(null);
  const [historyState, setHistoryState] = useState<HistoryState<ResumeDraft | null>>(() =>
    createHistory(null),
  );
  const [sharesState, setSharesState] = useState<ShareState | null>(null);

  const goToStep = useCallback(
    (next: CvStep) => {
      setStep(next);
      if (selectedId) storeStep(selectedId, next);
    },
    [selectedId],
  );

  const resetImportWizard = useCallback(() => {
    setImportStep("drop");
    setParsedContent(null);
    setParsedPhoto(null);
    setImportDragActive(false);
  }, []);

  const updateParsedBasics = (patch: Partial<ResumeBasics>) =>
    setParsedContent((current) =>
      current ? { ...current, basics: { ...current.basics, ...patch } } : current,
    );

  const openResume = useCallback(async (id: string) => {
    loadedRef.current = null;
    setSelectedId(id);
    rememberResumeId(id);
    try {
      const requested = new URLSearchParams(window.location.search).get("resume");
      if (requested !== id) {
        window.history.replaceState(null, "", `/cv?resume=${encodeURIComponent(id)}`);
      }
    } catch {
      // L'historique du navigateur peut être indisponible.
    }
    setLoading(true);
    setSaveState("idle");
    setError(null);
    try {
      const data = await cvApi.get(id);
      const nextDraft = toDraft(data);
      lastSavedRef.current = JSON.stringify(nextDraft);
      setResume(data);
      resetDraft(nextDraft);
      setStep(readStoredStep(id));
      loadedRef.current = id;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger ce CV."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    cvApi
      .list()
      .then((items) => {
        if (cancelled) return;
        setSummaries(items);
        const requested = new URLSearchParams(window.location.search).get("resume");
        const targetId = resolveCvResumeId(items, requested, readLastResumeId());
        if (targetId) void openResume(targetId);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(messageFor(err, "Impossible de charger vos CV."));
      });
    return () => {
      cancelled = true;
    };
  }, [openResume]);

  const coordinator = useMemo(
    () =>
      createSaveCoordinator<ResumeDraft>(
        async (job) => {
          try {
            setSaveState("saving");
            const saved = await cvApi.update(job.resumeId, job.value);
            lastSavedRef.current = job.serialized;
            setResume(saved);
            setSaveState("saved");
            setSummaries((items) =>
              (items ?? []).map((item) => (item.id === saved.id ? summaryOf(saved) : item)),
            );
          } catch (err) {
            setSaveState("idle");
            setError(messageFor(err, "Enregistrement impossible. Vérifiez les champs."));
          }
        },
        { debounceMs: 800 },
      ),
    [],
  );

  useEffect(() => {
    if (!draft || !selectedId || loadedRef.current !== selectedId) return;
    coordinator.schedule(
      { resumeId: selectedId, value: draft!, serialized: JSON.stringify(draft!) },
      800,
    );
  }, [draft, selectedId, coordinator]);

  const flushPendingSave = () => {
    if (selectedId) {
      void coordinator.flush({
        resumeId: selectedId,
        value: draft!,
        serialized: JSON.stringify(draft!),
      });
    }
  };

  useEffect(() => {
    let stored: string | null = null;
    try {
      stored = window.localStorage.getItem("cv-linkedin-import");
    } catch {
      return;
    }
    if (!stored) return;
    try {
      const result = parseStoredLinkedInImport(stored);
      if (!result) return;
      setParsedContent(result.content);
      setParsedPhoto(
        result.photo_base64 && result.photo_extension
          ? { base64: result.photo_base64, extension: result.photo_extension }
          : null,
      );
      setImportWarnings(result.warnings);
      setImportStep("review");
      setImportOpen(true);
    } finally {
      try {
        window.localStorage.removeItem("cv-linkedin-import");
      } catch {
        // ignore
      }
    }
  }, []);

  useEffect(() => {
    let revoked: string | null = null;
    let cancelled = false;
    if (!resume?.has_photo) {
      setPhotoUrl(null);
      return;
    }
    resumePhotoBlob(resume.id)
      .then((blob) => {
        if (cancelled) return;
        const url = URL.createObjectURL(blob);
        revoked = url;
        setPhotoUrl(url);
      })
      .catch(() => setPhotoUrl(null));
    return () => {
      cancelled = true;
      if (revoked) URL.revokeObjectURL(revoked);
    };
  }, [resume?.id, resume?.has_photo, photoVersion]);

  const clearMessages = () => {
    setError(null);
    setNotice(null);
  };

  const selectCreated = (created: Resume) => {
    const nextDraft = toDraft(created);
    lastSavedRef.current = JSON.stringify(nextDraft);
    setSummaries((items) => [summaryOf(created), ...(items ?? [])]);
    setResume(created);
    resetDraft(nextDraft);
    setSelectedId(created.id);
    loadedRef.current = created.id;
    setSaveState("saved");
    setStep(1);
    storeStep(created.id, 1);
  };

  const createResume = async (payload?: ResumeCreatePayload) => {
    clearMessages();
    setBusy(true);
    try {
      const created = await cvApi.create(payload ?? { title: "Mon CV", content: emptyResumeContent() });
      selectCreated(created);
      setNotice("Nouveau CV créé. Choisissez un modèle pour commencer.");
    } catch (err) {
      setError(messageFor(err, "Création impossible."));
    } finally {
      setBusy(false);
    }
  };

  const createFromExample = async (example: CvExample) => {
    clearMessages();
    setBusy(true);
    try {
      const meta = templateMeta(example.suggestedTemplate);
      const created = await cvApi.create({
        title: example.title,
        template_key: example.suggestedTemplate,
        accent_color: meta.default_accent,
        font_family: meta.default_font,
        font_size: 10,
        line_spacing: 1.15,
        language: "fr",
        content: structuredClone(example.content),
      });
      selectCreated(created);
      setExamplesOpen(false);
      setNotice(`Exemple « ${example.jobLabel} » créé. Personnalisez-le à votre image.`);
    } catch (err) {
      setError(messageFor(err, "Création depuis l'exemple impossible."));
    } finally {
      setBusy(false);
    }
  };

  const openLetterModal = () => {
    if (!draft) return;
    setLetterForm({
      job_title: "",
      recipient_company: "",
      recipient_name: "",
      city: draft.content.basics.city || "",
    });
    setLetterOpen(true);
  };

  const createCoverLetter = async () => {
    if (!resume || !letterForm.job_title.trim()) return;
    clearMessages();
    setLetterBusy(true);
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
    } finally {
      setLetterBusy(false);
    }
  };

  const openTranslate = () => {
    if (!draft) return;
    setTranslateTarget(draft.language === "fr" ? "en" : "fr");
    setTranslateOpen(true);
  };

  const runTranslate = async () => {
    if (!resume) return;
    clearMessages();
    setTranslateBusy(true);
    await flushPendingSave();
    try {
      const result = await cvApi.translate(resume.id, translateTarget);
      setTranslatePreview(result);
      setTranslateOpen(false);
    } catch (err) {
      setError(messageFor(err, "Le service d'IA est momentanément indisponible."));
    } finally {
      setTranslateBusy(false);
    }
  };

  const createTranslatedResume = async () => {
    if (!draft || !translatePreview) return;
    clearMessages();
    setBusy(true);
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
          const extension = type.split("/")[1] || "png";
          await uploadResumePhoto(
            created.id,
            new File([blob], `photo.${extension}`, { type }),
          );
        } catch {
          // Photo best-effort : la copie reste valide sans elle.
        }
      }
      setTranslatePreview(null);
      selectCreated(created);
      setNotice(`Version ${translateTarget.toUpperCase()} créée.`);
    } catch (err) {
      setError(messageFor(err, "Création de la version traduite impossible."));
    } finally {
      setBusy(false);
    }
  };

  const runAnalysis = async () => {
    if (!draft || !resume) return;
    setAnalysisBusy(true);
    await flushPendingSave();
    try {
      const result = await cvApi.analyze({
        content: draft.content,
        job_description: draft.job_description,
        language: draft.language,
      });
      setAnalysis(result);
    } catch (err) {
      setError(messageFor(err, "L'analyse de l'offre est impossible."));
    } finally {
      setAnalysisBusy(false);
    }
  };

  const addMissingSkills = (skills: string[]) => {
    if (!draft) return;
    updateContent((next) => {
      for (const skill of skills) {
        if (next.skills.some((candidate) => candidate.name.toLowerCase() === skill.toLowerCase())) {
          continue;
        }
        next.skills.push({ name: skill, level: 3, category: "" });
      }
    });
  };

  const openRewrite = async () => {
    if (!draft || !resume) return;
    clearMessages();
    setRewriteBusy(true);
    await flushPendingSave();
    try {
      const result = await cvApi.rewrite(resume.id, {
        job_description: draft.job_description,
      });
      setRewriteResult(result);
    } catch (err) {
      setError(messageFor(err, "La réécriture est impossible."));
    } finally {
      setRewriteBusy(false);
    }
  };

  const applyRewriteContent = async (content: ResumeContent) => {
    if (!draft || !resume) return;
    void cvApi
      .createVersion(resume.id, "Avant réécriture")
      .catch(() => undefined);
    const next: ResumeDraft = { ...draft, content };
    commitDraft(next);
    setRewriteResult(null);
    await flushPendingSave();
  };

  const handleLinkedInAuthorize = async () => {
    try {
      const result = await cvApi.linkedinAuthorize();
      setLinkedinAuthorize(result);
      if (result.configured && result.authorize_url) {
        window.location.href = result.authorize_url;
      } else {
        setLinkedinTips(
          "LinkedIn OAuth n'est pas configuré. Exportez votre profil en PDF depuis LinkedIn, puis importez ce PDF ci-dessus.",
        );
      }
    } catch (err) {
      setError(messageFor(err, "La connexion LinkedIn est indisponible."));
    }
  };

  const duplicateResume = async (id: string) => {
    clearMessages();
    setBusy(true);
    try {
      const created = await cvApi.duplicate(id);
      selectCreated(created);
      setNotice("CV dupliqué.");
    } catch (err) {
      setError(messageFor(err, "Duplication impossible."));
    } finally {
      setBusy(false);
    }
  };

  const removeResume = async (id: string) => {
    if (!window.confirm("Supprimer ce CV ? Cette action est définitive.")) return;
    clearMessages();
    setBusy(true);
    try {
      await cvApi.remove(id);
      const next = (summaries ?? []).filter((item) => item.id !== id);
      setSummaries(next);
      if (selectedId === id) {
        if (next[0]) {
          await openResume(next[0].id);
        } else {
          setSelectedId(null);
          setResume(null);
          resetDraft(null);
          loadedRef.current = null;
        }
      }
      setNotice("CV supprimé.");
    } catch (err) {
      setError(messageFor(err, "Suppression impossible."));
    } finally {
      setBusy(false);
    }
  };

  const loadDraft = (next: ResumeDraft | null) => {
    draftRef.current = next;
    setDraft(next);
  };

  const resetDraft = (next: ResumeDraft | null) => {
    draftRef.current = next;
    setDraft(next);
    setHistoryState(createHistory(next));
  };

  const commitDraft = (next: ResumeDraft | null) => {
    draftRef.current = next;
    setDraft(next);
    setHistoryState((h) => pushHistory(h, next));
  };

  const patchDraft = (patch: Partial<ResumeDraft>) => {
    const current = draftRef.current;
    if (!current) return;
    commitDraft({ ...current, ...patch });
  };

  const undoDraft = () => {
    if (historyState.past.length === 0) return;
    const next = undoHistory(historyState);
    setHistoryState(next);
    loadDraft(next.present);
  };

  const redoDraft = () => {
    if (historyState.future.length === 0) return;
    const next = redoHistory(historyState);
    setHistoryState(next);
    loadDraft(next.present);
  };

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== "z") return;
      if (!shouldHandleUndoShortcut(event.target)) return;
      event.preventDefault();
      if (event.shiftKey) redoDraft();
      else undoDraft();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  });

  const updateContent = (mutate: (content: ResumeContent) => void) => {
    const current = draftRef.current;
    if (!current) return;
    const content = JSON.parse(JSON.stringify(current.content)) as ResumeContent;
    mutate(content);
    commitDraft({ ...current, content });
  };

  const updateBasics = (patch: Partial<ResumeBasics>) => {
    updateContent((content) => {
      content.basics = { ...content.basics, ...patch };
    });
  };

  const updateExperience = (index: number, patch: Partial<ResumeExperience>) => {
    updateContent((content) => {
      content.experiences[index] = { ...content.experiences[index], ...patch };
    });
  };

  const requestSuggestion = async (
    payload: AiSuggestPayload,
    apply: (text: string) => void,
    applyExperience?: (patch: { description?: string; achievements?: string[] } | null) => void,
  ) => {
    clearMessages();
    setAiBusy(true);
    try {
      const result = await cvApi.suggestAi(payload);
      setPendingSuggestion({ original: payload.current_text ?? "", payload, result, apply, applyExperience });
    } catch (err) {
      setError(messageFor(err, "Le service d'IA est momentanément indisponible."));
    } finally {
      setAiBusy(false);
    }
  };

  const startExtraction = async (file: File) => {
    clearMessages();
    setBusy(true);
    setImportStep("extracting");
    setImportWarnings([]);
    try {
      const result = await importResumeFile(file);
      setParsedContent(result.content);
      setParsedPhoto(
        result.photo_base64 && result.photo_extension
          ? { base64: result.photo_base64, extension: result.photo_extension }
          : null,
      );
      setImportWarnings(result.warnings);
      setImportStep("review");
    } catch (err) {
      setImportStep("drop");
      setError(
        messageFor(
          err,
          "Import impossible. Le fichier doit être un PDF, Word (.doc/.docx) ou image.",
        ),
      );
    } finally {
      setBusy(false);
    }
  };

  const uploadParsedPhoto = async (resumeId: string) => {
    if (!parsedPhoto) return;
    try {
      const binary = atob(parsedPhoto.base64);
      const bytes = Uint8Array.from(binary, (c) => c.charCodeAt(0));
      const mime =
        parsedPhoto.extension === "jpg" || parsedPhoto.extension === "jpeg"
          ? "image/jpeg"
          : `image/${parsedPhoto.extension}`;
      const file = new File([bytes], `photo.${parsedPhoto.extension}`, { type: mime });
      const updated = await uploadResumePhoto(resumeId, file);
      setResume(updated);
      setPhotoVersion((value) => value + 1);
      setSummaries((items) =>
        (items ?? []).map((item) => (item.id === updated.id ? summaryOf(updated) : item)),
      );
    } catch {
      // Photo optionnelle : l'utilisateur pourra l'ajouter manuellement à l'étape Design.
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
        await uploadParsedPhoto(updated.id);
        resetDraft(nextDraft);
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
        await uploadParsedPhoto(created.id);
        setStep(2);
        storeStep(created.id, 2);
        setNotice("CV importé. Vérifiez et complétez les informations détectées.");
      }
      setImportStep("done");
    } catch (err) {
      setImportStep("review");
      setError(
        messageFor(err, "Import impossible. Le fichier doit être un PDF, Word (.doc/.docx) ou image."),
      );
    } finally {
      setBusy(false);
    }
  };

  const handleLinkedIn = async () => {
    if (!linkedinUrl.trim()) return;
    clearMessages();
    setBusy(true);
    setLinkedinTips(null);
    try {
      const result = await importLinkedInProfile(linkedinUrl.trim());
      setLinkedinTips(result.instructions);
      if (resume) {
        setStep(2);
        storeStep(resume.id, 2);
      }
    } catch (err) {
      setError(messageFor(err, "URL LinkedIn invalide."));
    } finally {
      setBusy(false);
    }
  };

  const handlePhoto = async (file?: File) => {
    if (!file || !resume) return;
    if (file.size > 2 * 1024 * 1024) {
      setError("La photo doit faire moins de 2 Mo (JPEG, PNG ou WebP).");
      return;
    }
    clearMessages();
    setBusy(true);
    try {
      const updated = await uploadResumePhoto(resume.id, file);
      setResume(updated);
      setPhotoVersion((value) => value + 1);
      setSummaries((items) =>
        (items ?? []).map((item) => (item.id === updated.id ? summaryOf(updated) : item)),
      );
      setNotice("Photo mise à jour.");
    } catch (err) {
      setError(messageFor(err, "Cette image n'a pas pu être utilisée."));
    } finally {
      setBusy(false);
      if (photoInputRef.current) photoInputRef.current.value = "";
    }
  };

  const removePhoto = async () => {
    if (!resume) return;
    clearMessages();
    setBusy(true);
    try {
      const updated = await cvApi.removePhoto(resume.id);
      setResume(updated);
      setPhotoVersion((value) => value + 1);
      setSummaries((items) =>
        (items ?? []).map((item) => (item.id === updated.id ? summaryOf(updated) : item)),
      );
      setNotice("Photo supprimée.");
    } catch (err) {
      setError(messageFor(err, "Suppression de la photo impossible."));
    } finally {
      setBusy(false);
    }
  };

  const handleExport = async (format: CvExportFormat) => {
    if (!resume) return;
    clearMessages();
    setBusy(true);
    await flushPendingSave();
    try {
      const blob = await exportResumeBlob(resume.id, format);
      saveBlob(blob, `${slugify(draft?.title ?? resume.title)}_cv.${format}`);
      setNotice(`Export ${format.toUpperCase()} téléchargé.`);
    } catch (err) {
      setError(messageFor(err, "Export impossible."));
    } finally {
      setBusy(false);
    }
  };

  const content = draft?.content ?? null;
  const basicsName = content
    ? `${content.basics.first_name} ${content.basics.last_name}`.trim()
    : "";
  const experienceAiContext = (item: ResumeExperience) => ({
    title: item.title,
    company: item.company,
    start_date: item.start_date,
    end_date: item.end_date,
    current: item.current,
    basics: { name: basicsName, headline: content?.basics.headline ?? "" },
  });
  const filled = content ? resumeFilledSections(content) : 0;
  const templates: CvTemplate[] = CV_TEMPLATES;

  const sectionLabelFor = (key: CvSectionKey): string => {
    const labels = cvLabels(draft?.language ?? "fr");
    if (key === "summary") return labels.profile;
    if (key === "custom_sections")
      return draft?.language === "en" ? "Custom sections" : "Sections personnalisées";
    return labels[key] ?? key;
  };

  const fullSectionOrder = content ? resolveSectionKeys(content.section_order ?? [], []) : [];
  const hiddenSectionSet = new Set<CvSectionKey>(content?.hidden_sections ?? []);

  type RepeatListName =
    | "experiences"
    | "education"
    | "skills"
    | "languages"
    | "interests"
    | "qualities"
    | "certifications";

  const repeatDragHandlers = (listName: RepeatListName, index: number) => {
    return {
      draggable: true,
      onDragStart: (event: RDragEvent) => {
        event.dataTransfer.setData("text/plain", String(index));
        event.dataTransfer.effectAllowed = "move";
      },
      onDragOver: (event: RDragEvent) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
      },
      onDrop: (event: RDragEvent) => {
        event.preventDefault();
        const from = Number(event.dataTransfer.getData("text/plain"));
        const target = (event.target as HTMLElement).closest("[data-repeat-index]");
        const to = target ? Number((target as HTMLElement).dataset.repeatIndex) : from;
        if (!Number.isInteger(from) || !Number.isInteger(to) || from === to || from < 0 || to < 0) return;
        const current: unknown[] =
          listName === "experiences"
            ? (draftRef.current?.content.experiences ?? [])
            : listName === "education"
              ? (draftRef.current?.content.education ?? [])
              : listName === "skills"
                ? (draftRef.current?.content.skills ?? [])
                : listName === "languages"
                  ? (draftRef.current?.content.languages ?? [])
                  : listName === "interests"
                    ? (draftRef.current?.content.interests ?? [])
                    : listName === "qualities"
                      ? (draftRef.current?.content.qualities ?? [])
                      : (draftRef.current?.content.certifications ?? []);
        const next = reorderItems(current, from, to);
        if (next === current) return;
        updateContent((nextContent) => {
          if (listName === "experiences") nextContent.experiences = next as ResumeExperience[];
          else if (listName === "education")
            nextContent.education = next as ResumeEducation[];
          else if (listName === "skills") nextContent.skills = next as ResumeSkill[];
          else if (listName === "languages")
            nextContent.languages = next as ResumeLanguage[];
          else if (listName === "interests")
            nextContent.interests = next as ResumeInterest[];
          else if (listName === "qualities") nextContent.qualities = next as string[];
          else nextContent.certifications = next as ResumeCertification[];
        });
      },
    };
  };

  const customSectionDragHandlers = (sectionIndex: number) => {
    return {
      draggable: true,
      onDragStart: (event: RDragEvent) => {
        event.dataTransfer.setData("text/plain", String(sectionIndex));
        event.dataTransfer.effectAllowed = "move";
      },
      onDragOver: (event: RDragEvent) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
      },
      onDrop: (event: RDragEvent) => {
        event.preventDefault();
        const target = (event.target as HTMLElement).closest("[data-custom-section-index]");
        if (!target) return;
        if ((event.target as HTMLElement).closest("[data-custom-section-item-index]")) return;
        const from = Number(event.dataTransfer.getData("text/plain"));
        const to = Number((target as HTMLElement).dataset.customSectionIndex);
        if (!Number.isInteger(from) || !Number.isInteger(to) || from === to || from < 0 || to < 0) return;
        const current: ResumeCustomSection[] =
          draftRef.current?.content.custom_sections ?? [];
        const next = reorderItems(current, from, to);
        if (next === current) return;
        updateContent((nextContent) => {
          nextContent.custom_sections = next;
        });
      },
    };
  };

  const customSectionItemDragHandlers = (sectionIndex: number, itemIndex: number) => {
    return {
      draggable: true,
      onDragStart: (event: RDragEvent) => {
        event.dataTransfer.setData("text/plain", String(itemIndex));
        event.dataTransfer.effectAllowed = "move";
      },
      onDragOver: (event: RDragEvent) => {
        event.preventDefault();
        event.dataTransfer.dropEffect = "move";
      },
      onDrop: (event: RDragEvent) => {
        event.preventDefault();
        const target = (event.target as HTMLElement).closest("[data-custom-section-item-index]");
        if (!target) return;
        const from = Number(event.dataTransfer.getData("text/plain"));
        const to = Number((target as HTMLElement).dataset.customSectionItemIndex);
        if (!Number.isInteger(from) || !Number.isInteger(to) || from === to || from < 0 || to < 0) return;
        const sections: ResumeCustomSection[] =
          draftRef.current?.content.custom_sections ?? [];
        const next = reorderCustomSectionItems(sections, sectionIndex, from, to);
        if (next === sections) return;
        updateContent((nextContent) => {
          nextContent.custom_sections = next;
        });
      },
    };
  };

  const moveSection = (key: CvSectionKey, dir: -1 | 1) => {
    const zone = SECTION_ZONES.MAIN.includes(key) ? SECTION_ZONES.MAIN : SECTION_ZONES.SIDE;
    const zoneKeys = fullSectionOrder.filter((candidate) => zone.includes(candidate));
    const neighbour = zoneKeys[zoneKeys.indexOf(key) + dir];
    if (!neighbour) return;
    updateContent((next) => {
      const full = resolveSectionKeys(next.section_order ?? [], []);
      const a = full.indexOf(key);
      const b = full.indexOf(neighbour);
      if (a === -1 || b === -1) return;
      [full[a], full[b]] = [full[b], full[a]];
      next.section_order = full;
    });
  };

  const toggleSectionVisibility = (key: CvSectionKey) => {
    updateContent((next) => {
      const hidden = next.hidden_sections ?? [];
      next.hidden_sections = hidden.includes(key)
        ? hidden.filter((candidate) => candidate !== key)
        : [...hidden, key];
    });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-blue/10 text-blue">
            <FileUser className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">Mon CV</h1>
            <p className="mt-1 text-sm text-muted">
              Créez, importez et exportez vos CV. Vos documents restent privés et sont
              enregistrés automatiquement.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            onClick={() => setExamplesOpen((value) => !value)}
            aria-expanded={examplesOpen}
          >
            <LayoutTemplate className="h-4 w-4" />
            Exemples
          </Button>
          <Button
            variant="secondary"
            onClick={() => {
              setImportOpen((value) => !value);
              resetImportWizard();
            }}
          >
            <Upload className="h-4 w-4" />
            Importer
          </Button>
          <Button variant="secondary" onClick={() => createResume()} disabled={busy}>
            <Plus className="h-4 w-4" />
            Nouveau CV
          </Button>
        </div>
      </div>

      {error ? (
        <Alert variant="danger" title="Une erreur est survenue">
          {error}
        </Alert>
      ) : null}
      {notice ? (
        <Alert variant="success" title="C'est noté">
          {notice}
        </Alert>
      ) : null}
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

      {importOpen ? (
        <Card>
          <CardHeader>
            <CardTitle>Importer un CV existant</CardTitle>
            <CardDescription>
              Repartez d&apos;un PDF ou Word (.doc/.docx) pour préremplir votre brouillon
              éditable.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-6">
            {importStep === "drop" ? (
              <div className="space-y-2">
                <div
                  data-testid="import-dropzone"
                  onClick={() => {
                    if (!busy) importInputRef.current?.click();
                  }}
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
                    PDF, Word (.doc/.docx) ou image (.png/.jpg/.jpeg), 20 Mo maximum. Le
                    contenu est converti en champs éditables.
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
                  accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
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
                {parsedPhoto ? (
                  <div className="flex items-center gap-3">
                    <Image
                      src={`data:image/${parsedPhoto.extension === "jpg" ? "jpeg" : parsedPhoto.extension};base64,${parsedPhoto.base64}`}
                      alt="Photo détectée"
                      width={64}
                      height={64}
                      unoptimized
                      className="h-16 w-16 rounded-full object-cover"
                    />
                    <p className="text-xs text-muted">Photo détectée dans le fichier importé.</p>
                  </div>
                ) : null}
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
                {(
                  [
                    ["Expériences", parsedContent.experiences.length],
                    ["Formation", parsedContent.education.length],
                    ["Compétences", parsedContent.skills.length],
                    ["Langues", parsedContent.languages.length],
                    ["Certifications", parsedContent.certifications.length],
                    ["Centres d'intérêt", parsedContent.interests.length],
                    ["Qualités", parsedContent.qualities.length],
                    ["Sections personnalisées", parsedContent.custom_sections.length],
                  ] as [string, number][]
                )
                  .filter(([, count]) => count > 0)
                  .map(([label, count]) => (
                    <p key={label} className="text-xs text-muted">
                      {label} : {count}
                    </p>
                  ))}
                <div className="max-h-[420px] overflow-auto rounded-md bg-slate-100 p-3">
                  <ResumePreview
                    content={parsedContent}
                    templateKey={draft?.template_key ?? "classic"}
                    accentColor={draft?.accent_color ?? "#2563EB"}
                    fontFamily={draft?.font_family ?? "helvetica"}
                    font_size={draft?.font_size ?? 10}
                    line_spacing={draft?.line_spacing ?? 1.15}
                    language={draft?.language ?? "fr"}
                    photoUrl={
                      parsedPhoto
                        ? `data:image/${parsedPhoto.extension === "jpg" ? "jpeg" : parsedPhoto.extension};base64,${parsedPhoto.base64}`
                        : null
                    }
                    decorative
                  />
                </div>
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
            <div className="space-y-2">
              <Label>Depuis LinkedIn</Label>
              <div className="flex flex-col gap-2 sm:flex-row">
                <Input
                  aria-label="URL du profil LinkedIn"
                  value={linkedinUrl}
                  onChange={(event) => setLinkedinUrl(event.target.value)}
                  placeholder="https://www.linkedin.com/in/votre-profil"
                />
                <Button variant="secondary" onClick={handleLinkedIn} disabled={busy}>
                  <Linkedin className="h-4 w-4" />
                  Continuer
                </Button>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void handleLinkedInAuthorize()}
                disabled={busy}
              >
                <Linkedin className="h-4 w-4" />
                Importer via OAuth LinkedIn
              </Button>
              {linkedinTips ? (
                <Alert variant="info" title="Export LinkedIn requis">
                  {linkedinTips}
                </Alert>
              ) : (
                <p className="text-xs text-muted">
                  LinkedIn ne permet pas l&apos;extraction directe. Exportez votre profil en PDF
                  depuis LinkedIn, puis importez ce PDF ci-dessus.
                </p>
              )}
            </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {examplesOpen ? (
        <Card>
          <CardHeader>
            <CardTitle>Exemples de CV par métier</CardTitle>
            <CardDescription>
              Pars d&apos;un exemple fictif déjà rempli, puis personnalise-le à ton image en un clic.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {CV_EXAMPLES.map((example) => {
                const meta = templateMeta(example.suggestedTemplate);
                return (
                  <div
                    key={example.id}
                    className="space-y-3 rounded-lg border border-border p-3"
                  >
                    <div className="pointer-events-none h-72 overflow-hidden rounded-md bg-slate-100">
                      <ResumePreview
                        content={example.content}
                        templateKey={example.suggestedTemplate}
                        accentColor={meta.default_accent}
                        fontFamily={meta.default_font}
                        font_size={10}
                        line_spacing={1.15}
                        language="fr"
                        photoUrl={null}
                        decorative
                      />
                    </div>
                    <div>
                      <p className="text-sm font-medium text-foreground">{example.jobLabel}</p>
                      <p className="text-xs text-muted">{example.title}</p>
                    </div>
                    <Button
                      variant="secondary"
                      size="sm"
                      className="w-full"
                      onClick={() => void createFromExample(example)}
                      disabled={busy}
                    >
                      Utiliser cet exemple
                    </Button>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {summaries === null ? (
        <div className="grid gap-6 xl:grid-cols-[220px_minmax(0,1fr)]">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-96 w-full" />
        </div>
      ) : summaries.length === 0 ? (
        <Card className="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-blue/10 text-blue">
            <FileUser className="h-7 w-7" />
          </span>
          <CardTitle>Créez votre premier CV</CardTitle>
          <CardDescription className="max-w-md">
            Partez d&apos;une page blanche ou importez un CV existant. Vous pourrez le modifier,
            le dupliquer et l&apos;exporter en PDF ou DOCX.
          </CardDescription>
          <div className="mt-2 flex flex-wrap justify-center gap-2">
            <Button onClick={() => createResume()} disabled={busy}>
              <Plus className="h-4 w-4" />
              Créer un CV
            </Button>
            <Button variant="secondary" onClick={() => setImportOpen(true)}>
              <Upload className="h-4 w-4" />
              Importer un CV
            </Button>
            <Button variant="secondary" onClick={() => setExamplesOpen(true)}>
              <LayoutTemplate className="h-4 w-4" />
              Partir d&apos;un exemple
            </Button>
          </div>
        </Card>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[200px_minmax(0,1fr)_minmax(460px,1.15fr)]">
          <Card className="h-fit">
            <CardHeader>
              <CardTitle>Mes CV</CardTitle>
              <CardDescription>{summaries.length} document(s)</CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 pt-0">
              {summaries.map((item) => (
                <div
                  key={item.id}
                  className={cn(
                    "group rounded-lg border px-3 py-2 transition-colors",
                    selectedId === item.id
                      ? "border-blue/40 bg-blue/5"
                      : "border-border hover:bg-background",
                  )}
                >
                  <button
                    type="button"
                    onClick={() => openResume(item.id)}
                    className="w-full text-left"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-sm font-medium text-foreground">
                        {item.title}
                      </span>
                      <Badge variant={item.status === "complete" ? "success" : "neutral"}>
                        {item.status === "complete" ? "Complet" : "Brouillon"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted">
                      Modifié le {formatDate(item.updated_at)}
                    </p>
                  </button>
                  <div className="mt-2 flex gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => duplicateResume(item.id)}
                      disabled={busy}
                      aria-label={`Dupliquer ${item.title}`}
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => removeResume(item.id)}
                      disabled={busy}
                      aria-label={`Supprimer ${item.title}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>

          {loading || !draft || !content ? (
            <Skeleton className="h-96 w-full" />
          ) : (
            <div className="space-y-4">
              <Card className="p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                  <Field label="Nom du CV" className="flex-1">
                    <Input
                      aria-label="Nom du CV"
                      value={draft.title}
                      onChange={(event) => patchDraft({ title: event.target.value })}
                      maxLength={120}
                    />
                  </Field>
                  <div className="flex items-center gap-2 pb-2 text-xs text-muted">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={undoDraft}
                      disabled={historyState.past.length === 0}
                      aria-label="Revenir en arrière"
                    >
                      <Undo2 className="h-4 w-4" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={redoDraft}
                      disabled={historyState.future.length === 0}
                      aria-label="Rétablir"
                    >
                      <Redo2 className="h-4 w-4" />
                    </Button>
                    {saveState === "saving" ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Enregistrement…
                      </>
                    ) : saveState === "saved" ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-success" />
                        Enregistré
                      </>
                    ) : (
                      <>Modifications en attente</>
                    )}
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <Badge variant={resume?.status === "complete" ? "success" : "neutral"}>
                    {resume?.status === "complete" ? "CV complet" : "Brouillon"}
                  </Badge>
                  <Badge variant="neutral">{filled}/10 sections remplies</Badge>
                  <Badge variant="blue">{templateMeta(draft.template_key).name}</Badge>
                </div>
              </Card>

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

              {step === 1 ? (
                <Panel title="Modèle" description="Choisissez un modèle, puis cliquez sur Suivant.">
                {CV_FAMILIES.map((family) => (
                  <div key={family.key} className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">
                      {family.label} · {templates.filter((t) => t.family === family.key).length}
                    </p>
                    <div className="grid gap-2 sm:grid-cols-3">
                      {templates
                        .filter((template) => template.family === family.key)
                        .map((template) => (
                          <button
                            key={template.key}
                            type="button"
                            aria-label={`Modèle ${template.name}`}
                            aria-pressed={draft.template_key === template.key}
                            onClick={() =>
                              patchDraft({
                                template_key: template.key,
                                accent_color: template.default_accent,
                                font_family: template.default_font,
                              })
                            }
                            className={cn(
                              "rounded-lg border p-2.5 text-left transition-colors",
                              draft.template_key === template.key
                                ? "border-blue bg-blue/5 ring-2 ring-blue/30"
                                : "border-border hover:bg-background",
                            )}
                          >
                            <TemplateThumbnail
                              templateKey={template.key}
                              accentColor={template.default_accent}
                              fontFamily={template.default_font}
                            />
                            <div className="mt-2 flex items-center gap-2">
                              <span className="h-3 w-3 shrink-0 rounded-full" style={{ backgroundColor: template.default_accent }} />
                              <span className="flex-1 text-sm font-medium text-foreground">{template.name}</span>
                              {draft.template_key === template.key ? <Check className="h-4 w-4 text-blue" /> : null}
                            </div>
                            <p className="mt-1 text-xs text-muted">{template.description}</p>
                          </button>
                        ))}
                    </div>
                  </div>
                ))}

                </Panel>
              ) : null}

              {step === 2 ? (
                <>
              <Panel
                title="Informations personnelles"
                description="Coordonnées et informations complémentaires affichées en tête du CV."
              >
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field label="Prénom">
                    <Input
                      aria-label="Prénom"
                      value={content.basics.first_name}
                      onChange={(event) => updateBasics({ first_name: event.target.value })}
                    />
                  </Field>
                  <Field label="Nom">
                    <Input
                      aria-label="Nom"
                      value={content.basics.last_name}
                      onChange={(event) => updateBasics({ last_name: event.target.value })}
                    />
                  </Field>
                  <Field label="Titre professionnel" className="sm:col-span-2">
                    <Input
                      value={content.basics.headline}
                      onChange={(event) => updateBasics({ headline: event.target.value })}
                      placeholder="Data Analyst senior"
                    />
                  </Field>
                  <Field label="Email">
                    <Input
                      type="email"
                      value={content.basics.email}
                      onChange={(event) => updateBasics({ email: event.target.value })}
                    />
                  </Field>
                  <Field label="Téléphone">
                    <Input
                      value={content.basics.phone}
                      onChange={(event) => updateBasics({ phone: event.target.value })}
                    />
                  </Field>
                  <Field label="Date de naissance">
                    <YearMonthPicker
                      label="Date de naissance"
                      value={content.basics.birth_date}
                      onChange={(value) => updateBasics({ birth_date: value })}
                    />
                  </Field>
                  <Field label="Adresse" className="sm:col-span-2">
                    <Input
                      value={content.basics.address}
                      onChange={(event) => updateBasics({ address: event.target.value })}
                    />
                  </Field>
                </div>
                <OptionalBasicsFields
                  key={selectedId ?? "new"}
                  basics={content.basics}
                  onChange={updateBasics}
                />
              </Panel>

              <Panel title="Profil" description="Accroche de quelques lignes.">
                <RichTextEditor
                  ariaLabel="Accroche"
                  rows={4}
                  value={content.summary}
                  onChange={(value) =>
                    updateContent((next) => {
                      next.summary = value;
                    })
                  }
                  placeholder="Décrivez votre parcours et vos points forts."
                />
                <div className="mt-2 flex justify-end">
                  <AiSuggestionButton
                    label="Suggestion IA pour l'accroche"
                    busy={aiBusy}
                    onClick={() =>
                      void requestSuggestion(
                        {
                          kind: "summary",
                          language: draft.language,
                          current_text: richTextToPlainText(content.summary),
                          resume_id: selectedId ?? undefined,
                          context: {
                            basics: { name: basicsName, headline: content.basics.headline },
                            skills: content.skills.map((skill) => skill.name).filter(Boolean),
                          },
                        },
                        (text) =>
                          updateContent((next) => {
                            next.summary = text;
                          }),
                      )
                    }
                  />
                </div>
              </Panel>

                </>
              ) : null}

              {step === 3 ? (
                <>
              <Panel title="Sections du CV" description="Ordre et visibilité des rubriques dans le CV.">
                {(
                  [
                    ["Colonne principale", SECTION_ZONES.MAIN],
                    ["Colonne latérale", SECTION_ZONES.SIDE],
                  ] as const
                ).map(([zoneTitle, zoneKeys]) => (
                  <div key={zoneTitle} className="space-y-2">
                    <p className="text-xs font-semibold uppercase tracking-wide text-muted">{zoneTitle}</p>
                    {fullSectionOrder
                      .filter((key) => zoneKeys.includes(key))
                      .map((key, zoneIndex, keysInZone) => {
                        const label = sectionLabelFor(key);
                        const hidden = hiddenSectionSet.has(key);
                        return (
                          <div
                            key={key}
                            data-section-key={key}
                            draggable
                            onDragStart={(event) => {
                              event.dataTransfer.setData("text/plain", key);
                              event.dataTransfer.effectAllowed = "move";
                            }}
                            onDragOver={(event) => {
                              event.preventDefault();
                              event.dataTransfer.dropEffect = "move";
                            }}
                            onDrop={(event) => {
                              event.preventDefault();
                              const targetElement = (event.target as HTMLElement).closest(
                                "[data-section-key]",
                              );
                              if (!targetElement) return;
                              const targetKey = targetElement.getAttribute("data-section-key");
                              if (targetKey === null) return;
                              const next = reorderSectionKey(
                                fullSectionOrder,
                                key,
                                zoneKeys,
                                targetKey as CvSectionKey,
                              );
                              if (next === fullSectionOrder) return;
                              updateContent((nextContent) => {
                                nextContent.section_order = next;
                              });
                            }}
                            className={cn(
                              "flex items-center justify-between gap-2 rounded-md border border-border px-3 py-1.5",
                              hidden && "opacity-50",
                            )}
                          >
                            <span className="flex items-center gap-2 text-sm text-foreground">
                              <GripVertical className="h-4 w-4 shrink-0 text-muted" />
                              {label}
                            </span>
                            <div className="flex items-center gap-1">
                              <MoveButtons
                                noun={label}
                                onMove={(dir) => moveSection(key, dir)}
                                canMoveUp={zoneIndex > 0}
                                canMoveDown={zoneIndex < keysInZone.length - 1}
                              />
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => toggleSectionVisibility(key)}
                                aria-label={hidden ? `Afficher ${label}` : `Masquer ${label}`}
                              >
                                {hidden ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                              </Button>
                            </div>
                          </div>
                        );
                      })}
                  </div>
                ))}
              </Panel>

              <Panel
                title="Expériences"
                description="Postes, missions et réalisations."
                count={content.experiences.length}
              >
                {content.experiences.map((item, index) => (
                  <RepeatItem
                    key={index}
                    dragHandlers={repeatDragHandlers("experiences", index)}
                    dragIndex={index}
                    title={item.title || `Expérience ${index + 1}`}
                    onRemove={() =>
                      updateContent((next) => {
                        next.experiences.splice(index, 1);
                      })
                    }
                    moveNoun="l'expérience"
                    canMoveUp={index > 0}
                    canMoveDown={index < content.experiences.length - 1}
                    onMove={(dir) =>
                      updateContent((next) => {
                        next.experiences = moveItem(next.experiences, index, dir);
                      })
                    }
                  >
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="Poste">
                        <Input
                          value={item.title}
                          onChange={(event) =>
                            updateExperience(index, { title: event.target.value })
                          }
                        />
                      </Field>
                      <Field label="Entreprise">
                        <Input
                          value={item.company}
                          onChange={(event) =>
                            updateExperience(index, { company: event.target.value })
                          }
                        />
                      </Field>
                      <Field label="Lieu">
                        <Input
                          value={item.location}
                          onChange={(event) =>
                            updateExperience(index, { location: event.target.value })
                          }
                        />
                      </Field>
                      <div className="grid grid-cols-2 gap-3">
                        <Field label="Début">
                          <YearMonthPicker
                            label="Début"
                            value={item.start_date}
                            onChange={(value) => updateExperience(index, { start_date: value })}
                          />
                        </Field>
                        <Field label="Fin">
                          <YearMonthPicker
                            label="Fin"
                            value={item.end_date}
                            disabled={item.current}
                            onChange={(value) => updateExperience(index, { end_date: value })}
                          />
                        </Field>
                      </div>
                    </div>
                    <label className="flex items-center gap-2 text-sm text-foreground">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-border"
                        checked={item.current}
                        onChange={(event) =>
                          updateExperience(index, {
                            current: event.target.checked,
                            end_date: event.target.checked ? null : item.end_date,
                          })
                        }
                      />
                      Poste actuel
                    </label>
                    <Field label="Description">
                      <RichTextEditor
                        ariaLabel="Description de l'expérience"
                        rows={3}
                        value={item.description}
                        onChange={(value) =>
                          updateExperience(index, { description: value })
                        }
                      />
                    </Field>
                    <div className="flex justify-end">
                      <AiSuggestionButton
                        label="Suggestion IA pour la description de l'expérience"
                        busy={aiBusy}
                        onClick={() =>
                          void requestSuggestion(
                            {
                              kind: "experience_description",
                              language: draft.language,
                              current_text: richTextToPlainText(item.description),
                              resume_id: selectedId ?? undefined,
                              context: experienceAiContext(item),
                            },
                            (text) => updateExperience(index, { description: text }),
                          )
                        }
                      />
                    </div>
                    <div className="flex justify-end">
                      <AiSuggestionButton
                        label="Suggestion IA complète de l'expérience"
                        busy={aiBusy}
                        onClick={() =>
                          void requestSuggestion(
                            {
                              kind: "experience_full",
                              language: draft.language,
                              current_text: richTextToPlainText(item.description),
                              resume_id: selectedId ?? undefined,
                              context: experienceAiContext(item),
                            },
                            (text) => updateExperience(index, { description: text }),
                            (patch) => {
                              if (patch == null) return;
                              const experiencePatch = buildExperiencePatch(patch.description, patch.achievements);
                              if (experiencePatch !== null) {
                                updateExperience(index, experiencePatch);
                              }
                            },
                          )
                        }
                      />
                    </div>
                    <Field label="Réalisations (une par ligne)">
                      <textarea
                        aria-label="Réalisations de l'expérience"
                        className={textareaClass}
                        rows={3}
                        value={item.achievements.join("\n")}
                        onChange={(event) =>
                          updateExperience(index, {
                            achievements: event.target.value.split("\n"),
                          })
                        }
                        placeholder="+20 % de conversion\nMise en place d'un pipeline data"
                      />
                    </Field>
                    <div className="flex justify-end">
                      <AiSuggestionButton
                        label="Suggestion IA pour les réalisations de l'expérience"
                        busy={aiBusy}
                        onClick={() =>
                          void requestSuggestion(
                            {
                              kind: "achievements",
                              language: draft.language,
                              current_text: item.achievements.join("\n"),
                              resume_id: selectedId ?? undefined,
                              context: experienceAiContext(item),
                            },
                            (text) =>
                              updateExperience(index, {
                                achievements: text
                                  .split("\n")
                                  .map((line) => line.trim().replace(/^[-•]\s+/, ""))
                                  .filter(Boolean),
                              }),
                          )
                        }
                      />
                    </div>
                  </RepeatItem>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.experiences.push(emptyExperience());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une expérience
                </Button>
              </Panel>

              <Panel
                title="Formation"
                description="Diplômes et cursus."
                count={content.education.length}
              >
                {content.education.map((item, index) => (
                  <RepeatItem
                    key={index}
                    dragHandlers={repeatDragHandlers("education", index)}
                    dragIndex={index}
                    title={item.degree || `Formation ${index + 1}`}
                    onRemove={() =>
                      updateContent((next) => {
                        next.education.splice(index, 1);
                      })
                    }
                    moveNoun="la formation"
                    canMoveUp={index > 0}
                    canMoveDown={index < content.education.length - 1}
                    onMove={(dir) =>
                      updateContent((next) => {
                        next.education = moveItem(next.education, index, dir);
                      })
                    }
                  >
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="Diplôme">
                        <Input
                          value={item.degree}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.education[index] = {
                                ...next.education[index],
                                degree: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <Field label="Établissement">
                        <Input
                          value={item.school}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.education[index] = {
                                ...next.education[index],
                                school: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <Field label="Lieu">
                        <Input
                          value={item.location}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.education[index] = {
                                ...next.education[index],
                                location: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <div className="grid grid-cols-2 gap-3">
                        <Field label="Début">
                          <YearMonthPicker
                            label="Début"
                            value={item.start_date}
                            onChange={(value) =>
                              updateContent((next) => {
                                next.education[index] = {
                                  ...next.education[index],
                                  start_date: value,
                                };
                              })
                            }
                          />
                        </Field>
                        <Field label="Fin">
                          <YearMonthPicker
                            label="Fin"
                            value={item.end_date}
                            disabled={item.current}
                            onChange={(value) =>
                              updateContent((next) => {
                                next.education[index] = {
                                  ...next.education[index],
                                  end_date: value,
                                };
                              })
                            }
                          />
                        </Field>
                      </div>
                    </div>
                    <label className="flex items-center gap-2 text-sm text-foreground">
                      <input
                        type="checkbox"
                        className="h-4 w-4 rounded border-border"
                        checked={item.current}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.education[index] = {
                              ...next.education[index],
                              current: event.target.checked,
                              end_date: event.target.checked ? null : item.end_date,
                            };
                          })
                        }
                      />
                      Formation en cours
                    </label>
                    <Field label="Description">
                      <RichTextEditor
                        ariaLabel="Description de la formation"
                        rows={2}
                        value={item.description}
                        onChange={(value) =>
                          updateContent((next) => {
                            next.education[index] = {
                              ...next.education[index],
                              description: value,
                            };
                          })
                        }
                      />
                    </Field>
                  </RepeatItem>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.education.push(emptyEducation());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une formation
                </Button>
              </Panel>

              <Panel title="Compétences" count={content.skills.length}>
                {content.skills.map((item, index) => (
                  <div key={index} data-repeat-index={index} {...repeatDragHandlers("skills", index)} className="flex flex-wrap items-end gap-2">
                    <Field label="Compétence" className="min-w-[180px] flex-1">
                      <Input
                        value={item.name}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.skills[index] = { ...next.skills[index], name: event.target.value };
                          })
                        }
                      />
                    </Field>
                    <Field label="Catégorie" className="min-w-[140px] flex-1">
                      <Input
                        value={item.category}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.skills[index] = {
                              ...next.skills[index],
                              category: event.target.value,
                            };
                          })
                        }
                      />
                    </Field>
                    <Field label="Niveau">
                      <select
                        aria-label="Niveau de la compétence"
                        className={selectClass}
                        value={item.level ?? ""}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.skills[index] = {
                              ...next.skills[index],
                              level: event.target.value === "" ? null : Number(event.target.value),
                            };
                          })
                        }
                      >
                        <option value="">Aucun</option>
                        {[1, 2, 3, 4, 5].map((level) => (
                          <option key={level} value={level}>
                            {level}/5
                          </option>
                        ))}
                      </select>
                    </Field>
                    <MoveButtons
                      noun="la compétence"
                      canMoveUp={index > 0}
                      canMoveDown={index < content.skills.length - 1}
                      onMove={(dir) =>
                        updateContent((next) => {
                          next.skills = moveItem(next.skills, index, dir);
                        })
                      }
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.skills.splice(index, 1);
                        })
                      }
                      aria-label="Supprimer la compétence"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.skills.push(emptySkill());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une compétence
                </Button>
              </Panel>

              <Panel title="Langues" count={content.languages.length}>
                {content.languages.map((item, index) => (
                  <div key={index} data-repeat-index={index} {...repeatDragHandlers("languages", index)} className="flex flex-wrap items-end gap-2">
                    <Field label="Langue" className="min-w-[180px] flex-1">
                      <Input
                        value={item.name}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.languages[index] = {
                              ...next.languages[index],
                              name: event.target.value,
                            };
                          })
                        }
                      />
                    </Field>
                    <Field label="Niveau" className="min-w-[140px] flex-1">
                      <Input
                        value={item.level}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.languages[index] = {
                              ...next.languages[index],
                              level: event.target.value,
                            };
                          })
                        }
                        placeholder="C1, courant…"
                      />
                    </Field>
                    <MoveButtons
                      noun="la langue"
                      canMoveUp={index > 0}
                      canMoveDown={index < content.languages.length - 1}
                      onMove={(dir) =>
                        updateContent((next) => {
                          next.languages = moveItem(next.languages, index, dir);
                        })
                      }
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.languages.splice(index, 1);
                        })
                      }
                      aria-label="Supprimer la langue"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.languages.push(emptyLanguage());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une langue
                </Button>
              </Panel>

              <Panel title="Certifications" count={content.certifications.length}>
                {content.certifications.map((item, index) => (
                  <div
                    key={index}
                    data-repeat-index={index}
                    {...repeatDragHandlers("certifications", index)}
                    className="space-y-3 rounded-lg border border-border bg-background/40 p-4"
                  >
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Field label="Nom">
                        <Input
                          value={item.name}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.certifications[index] = {
                                ...next.certifications[index],
                                name: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <Field label="Organisme">
                        <Input
                          value={item.issuer}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.certifications[index] = {
                                ...next.certifications[index],
                                issuer: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <Field label="Date">
                        <YearMonthPicker
                          label="Date"
                          value={item.date}
                          onChange={(value) =>
                            updateContent((next) => {
                              next.certifications[index] = {
                                ...next.certifications[index],
                                date: value,
                              };
                            })
                          }
                        />
                      </Field>
                      <Field label="Lien">
                        <Input
                          value={item.url}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.certifications[index] = {
                                ...next.certifications[index],
                                url: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                    </div>
                    <div className="flex items-center gap-1">
                      <MoveButtons
                        noun="la certification"
                        canMoveUp={index > 0}
                        canMoveDown={index < content.certifications.length - 1}
                        onMove={(dir) =>
                          updateContent((next) => {
                            next.certifications = moveItem(next.certifications, index, dir);
                          })
                        }
                      />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.certifications.splice(index, 1);
                        })
                      }
                    >
                      <Trash2 className="h-4 w-4" />
                      Supprimer
                    </Button>
                    </div>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.certifications.push(emptyCertification());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une certification
                </Button>
              </Panel>

              <Panel title="Centres d'intérêt" count={content.interests.length}>
                {content.interests.map((item, index) => (
                  <div key={index} data-repeat-index={index} {...repeatDragHandlers("interests", index)} className="flex items-end gap-2">
                    <Field label="Centre d'intérêt" className="flex-1">
                      <Input
                        value={item.name}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.interests[index] = { name: event.target.value };
                          })
                        }
                      />
                    </Field>
                    <MoveButtons
                      noun="le centre d'intérêt"
                      canMoveUp={index > 0}
                      canMoveDown={index < content.interests.length - 1}
                      onMove={(dir) =>
                        updateContent((next) => {
                          next.interests = moveItem(next.interests, index, dir);
                        })
                      }
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.interests.splice(index, 1);
                        })
                      }
                      aria-label="Supprimer le centre d'intérêt"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.interests.push(emptyInterest());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter un centre d'intérêt
                </Button>
              </Panel>

              <Panel title="Qualités" count={content.qualities.length}>
                {content.qualities.map((item, index) => (
                  <div key={index} data-repeat-index={index} {...repeatDragHandlers("qualities", index)} className="flex items-end gap-2">
                    <Field label="Qualité" className="flex-1">
                      <Input
                        aria-label={`Qualité ${index + 1}`}
                        value={item}
                        maxLength={64}
                        onChange={(event) =>
                          updateContent((next) => {
                            next.qualities[index] = event.target.value;
                          })
                        }
                      />
                    </Field>
                    <MoveButtons
                      noun="la qualité"
                      canMoveUp={index > 0}
                      canMoveDown={index < content.qualities.length - 1}
                      onMove={(dir) =>
                        updateContent((next) => {
                          next.qualities = moveItem(next.qualities, index, dir);
                        })
                      }
                    />
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.qualities.splice(index, 1);
                        })
                      }
                      aria-label="Supprimer la qualité"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.qualities.push("");
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une qualité
                </Button>
              </Panel>

              <Panel
                title="Sections personnalisées"
                description="Projets, publications, bénévolat…"
                count={content.custom_sections.length}
              >
                {content.custom_sections.map((section, sectionIndex) => (
                  <div
                    key={sectionIndex}
                    className="space-y-3 rounded-lg border border-border bg-background/40 p-4"
                    data-custom-section-index={sectionIndex}
                    {...customSectionDragHandlers(sectionIndex)}
                  >
                    <div className="flex items-end gap-2">
                      <Field label="Titre de la section" className="flex-1">
                        <Input
                          value={section.title}
                          onChange={(event) =>
                            updateContent((next) => {
                              next.custom_sections[sectionIndex] = {
                                ...next.custom_sections[sectionIndex],
                                title: event.target.value,
                              };
                            })
                          }
                        />
                      </Field>
                      <MoveButtons
                        noun="la section personnalisée"
                        canMoveUp={sectionIndex > 0}
                        canMoveDown={sectionIndex < content.custom_sections.length - 1}
                        onMove={(dir) =>
                          updateContent((next) => {
                            next.custom_sections = moveItem(next.custom_sections, sectionIndex, dir);
                          })
                        }
                      />
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() =>
                          updateContent((next) => {
                            next.custom_sections.splice(sectionIndex, 1);
                          })
                        }
                        aria-label="Supprimer la section"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                    {section.items.map((item, itemIndex) => (
                      <div
                        key={itemIndex}
                        className="space-y-2 rounded-md border border-border p-3"
                        data-custom-section-item-index={itemIndex}
                        {...customSectionItemDragHandlers(sectionIndex, itemIndex)}
                      >
                        <div className="grid gap-2 sm:grid-cols-3">
                          <Field label="Titre">
                            <Input
                              value={item.title}
                              onChange={(event) =>
                                updateContent((next) => {
                                  next.custom_sections[sectionIndex].items[itemIndex] = {
                                    ...next.custom_sections[sectionIndex].items[itemIndex],
                                    title: event.target.value,
                                  };
                                })
                              }
                            />
                          </Field>
                          <Field label="Sous-titre">
                            <Input
                              value={item.subtitle}
                              onChange={(event) =>
                                updateContent((next) => {
                                  next.custom_sections[sectionIndex].items[itemIndex] = {
                                    ...next.custom_sections[sectionIndex].items[itemIndex],
                                    subtitle: event.target.value,
                                  };
                                })
                              }
                            />
                          </Field>
                          <Field label="Date">
                            <Input
                              value={item.date}
                              onChange={(event) =>
                                updateContent((next) => {
                                  next.custom_sections[sectionIndex].items[itemIndex] = {
                                    ...next.custom_sections[sectionIndex].items[itemIndex],
                                    date: event.target.value,
                                  };
                                })
                              }
                            />
                          </Field>
                        </div>
                        <Field label="Description">
                          <RichTextEditor
                            ariaLabel="Description de l'élément"
                            rows={2}
                            value={item.description}
                            onChange={(value) =>
                              updateContent((next) => {
                                next.custom_sections[sectionIndex].items[itemIndex] = {
                                  ...next.custom_sections[sectionIndex].items[itemIndex],
                                  description: value,
                                };
                              })
                            }
                          />
                        </Field>
                        <div className="flex items-center gap-1">
                        <MoveButtons
                          noun="l'élément"
                          canMoveUp={itemIndex > 0}
                          canMoveDown={itemIndex < section.items.length - 1}
                          onMove={(dir) =>
                            updateContent((next) => {
                              next.custom_sections[sectionIndex].items = moveItem(
                                next.custom_sections[sectionIndex].items,
                                itemIndex,
                                dir,
                              );
                            })
                          }
                        />
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            updateContent((next) => {
                              next.custom_sections[sectionIndex].items.splice(itemIndex, 1);
                            })
                          }
                          aria-label="Supprimer l'élément"
                        >
                          <Trash2 className="h-4 w-4" />
                          Supprimer l&apos;élément
                        </Button>
                        </div>
                      </div>
                    ))}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() =>
                        updateContent((next) => {
                          next.custom_sections[sectionIndex].items.push({
                            title: "",
                            subtitle: "",
                            date: "",
                            description: "",
                          });
                        })
                      }
                    >
                      <Plus className="h-4 w-4" />
                      Ajouter un élément
                    </Button>
                  </div>
                ))}
                <Button
                  variant="secondary"
                  onClick={() =>
                    updateContent((next) => {
                      next.custom_sections.push(emptyCustomSection());
                    })
                  }
                >
                  <Plus className="h-4 w-4" />
                  Ajouter une section
                </Button>
              </Panel>
                </>
              ) : null}

              {step === 4 ? (
                <Panel title="Design" description="Couleur, police et photo.">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Couleur d'accent">
                    <div className="flex flex-wrap items-center gap-2">
                      {ACCENT_PRESETS.map((color) => (
                        <button
                          key={color}
                          type="button"
                          onClick={() => patchDraft({ accent_color: color })}
                          aria-label={`Couleur ${color}`}
                          className={cn(
                            "h-7 w-7 rounded-full border-2",
                            draft.accent_color.toLowerCase() === color.toLowerCase()
                              ? "border-foreground"
                              : "border-transparent",
                          )}
                          style={{ backgroundColor: color }}
                        />
                      ))}
                      <input
                        type="color"
                        value={draft.accent_color}
                        onChange={(event) => patchDraft({ accent_color: event.target.value })}
                        aria-label="Couleur personnalisée"
                        className="h-7 w-9 cursor-pointer rounded border border-border bg-transparent"
                      />
                    </div>
                  </Field>
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field label="Police">
                      <select
                        className={selectClass}
                        value={draft.font_family}
                        onChange={(event) =>
                          patchDraft({
                            font_family: event.target.value as ResumeDraft["font_family"],
                          })
                        }
                      >
                        {FONT_OPTIONS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Langue">
                      <select
                        aria-label="Langue"
                        className={selectClass}
                        value={draft.language}
                        onChange={(event) =>
                          patchDraft({
                            language: event.target.value as ResumeDraft["language"],
                          })
                        }
                      >
                        {LANGUAGE_OPTIONS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Taille du texte">
                      <select
                        aria-label="Taille du texte"
                        className={selectClass}
                        value={draft.font_size}
                        onChange={(event) =>
                          patchDraft({ font_size: Number(event.target.value) })
                        }
                      >
                        {FONT_SIZE_OPTIONS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                    </Field>
                    <Field label="Interligne">
                      <select
                        aria-label="Interligne"
                        className={selectClass}
                        value={draft.line_spacing}
                        onChange={(event) =>
                          patchDraft({ line_spacing: Number(event.target.value) })
                        }
                      >
                        {LINE_SPACING_OPTIONS.map((option) => (
                          <option key={option.value} value={option.value}>
                            {option.label}
                          </option>
                        ))}
                      </select>
                    </Field>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3 rounded-lg border border-border bg-background/40 p-3">
                  {photoUrl ? (
                    <Image
                      src={photoUrl}
                      alt="Photo du CV"
                      width={56}
                      height={56}
                      unoptimized
                      className="h-14 w-14 rounded-full object-cover"
                    />
                  ) : (
                    <span className="flex h-14 w-14 items-center justify-center rounded-full bg-surface text-muted">
                      <ImagePlus className="h-5 w-5" />
                    </span>
                  )}
                  <div className="flex-1">
                    <p className="text-sm font-medium text-foreground">Photo de profil</p>
                    <p className="text-xs text-muted">
                      JPEG, PNG ou WebP, 2 Mo maximum.{" "}
                      {templateMeta(draft.template_key).supports_photo
                        ? "Affichée sur ce modèle."
                        : "Ce modèle n'affiche pas la photo, mais elle reste enregistrée."}
                    </p>
                  </div>
                  <input
                    ref={photoInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    onChange={(event) => handlePhoto(event.target.files?.[0])}
                  />
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => photoInputRef.current?.click()}
                    disabled={busy}
                  >
                    <ImagePlus className="h-4 w-4" />
                    {photoUrl ? "Remplacer" : "Ajouter"}
                  </Button>
                  {photoUrl ? (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={removePhoto}
                      disabled={busy}
                      aria-label="Supprimer la photo"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  ) : null}
                </div>
                </Panel>
              ) : null}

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
                    <Button variant="secondary" onClick={openLetterModal} disabled={!resume || busy}>
                      <Mail className="h-4 w-4" />
                      Lettre de motivation
                    </Button>
                    <Button variant="secondary" onClick={openTranslate} disabled={!resume || busy}>
                      <Languages className="h-4 w-4" />
                      Traduire
                    </Button>
                  </div>
                </Panel>
              ) : null}

              {step === 6 ? (
                <>
              <div className="flex flex-wrap items-center gap-2">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => void openRewrite()}
                  disabled={!resume || rewriteBusy}
                >
                  <Sparkles className="h-4 w-4" />
                  Réécrire avec l&apos;IA
                </Button>
              </div>
              <JobAnalysisPanel
                jobDescription={draft?.job_description ?? ""}
                onJobDescriptionChange={(value) => patchDraft({ job_description: value })}
                onAnalyze={() => void runAnalysis()}
                busy={analysisBusy}
                analysis={analysis}
                onAddMissingSkills={(skills) => addMissingSkills(skills)}
              />
              <CoachPanel
                resumeId={selectedId ?? ""}
                jobDescription={draft?.job_description ?? ""}
                language={draft?.language ?? "fr"}
              />
              {selectedId ? (
                <HistoryPanel
                  resumeId={selectedId}
                  current={draft}
                  onRestore={(resume) => void openResume(resume.id)}
                />
              ) : null}
              {selectedId ? <SharePanel resumeId={selectedId} onNotice={setNotice} /> : null}
              {selectedId ? (
                <CommentsPanel
                  resumeId={selectedId}
                  sectionOptions={fullSectionOrder.map((key) => ({
                    key,
                    label: sectionLabelFor(key),
                  }))}
                />
              ) : null}
                </>
              ) : null}

              <div className="flex items-center justify-between pt-1">
                <Button
                  variant="secondary"
                  onClick={() => goToStep((step - 1) as CvStep)}
                  disabled={step === 1 || busy}
                >
                  Retour
                </Button>
                <span className="text-xs text-muted">Étape {step} sur {CV_STEPS.length}</span>
                <Button
                  onClick={() => goToStep((step + 1) as CvStep)}
                  disabled={step === CV_STEPS[CV_STEPS.length - 1].key || busy}
                >
                  Suivant
                </Button>
              </div>
            </div>
          )}

          <div className="xl:sticky xl:top-6 xl:self-start">
            <Card className="p-3">
              <div className="mb-2 flex items-center justify-between px-1">
                <p className="text-xs font-medium text-muted">Aperçu en direct</p>
                {draft ? (
                  <Badge variant="blue">{templateMeta(draft.template_key).name}</Badge>
                ) : null}
              </div>
              <div className="max-h-[calc(100vh-9rem)] overflow-auto rounded-md bg-slate-100 p-3">
                {draft && content ? (
                  <ResumePreview
                    content={content}
                    templateKey={draft.template_key}
                    accentColor={draft.accent_color}
                    fontFamily={draft.font_family}
                    font_size={draft.font_size}
                    line_spacing={draft.line_spacing}
                    language={draft.language}
                    photoUrl={photoUrl}
                  />
                ) : (
                  <div
                    className="flex min-h-[420px] items-center justify-center rounded bg-white text-sm text-slate-400"
                    style={{ fontFamily: fontCss("helvetica") }}
                  >
                    L&apos;aperçu de votre CV apparaîtra ici.
                  </div>
                )}
              </div>
            </Card>
          </div>
        </div>
      )}

      {pendingSuggestion ? (
        <SuggestionDiffModal
          original={pendingSuggestion.original}
          suggestion={pendingSuggestion.result}
          busyVariants={aiBusy}
          onRequestVariants={
            () =>
              void requestSuggestion(
                { ...pendingSuggestion.payload, kind: "variants" },
                pendingSuggestion.apply,
                pendingSuggestion.applyExperience,
              )
          }
          onApply={(text) => {
            pendingSuggestion.apply(text);
            setPendingSuggestion(null);
          }}
          onClose={() => setPendingSuggestion(null)}
          onRegenerate={
            () =>
              void requestSuggestion(
                { ...pendingSuggestion.payload, kind: "variants" },
                pendingSuggestion.apply,
                pendingSuggestion.applyExperience,
              )
          }
          onApplyExperience={
            pendingSuggestion.applyExperience
              ? (patch: { description?: string; achievements?: string[] } | null) => {
                  pendingSuggestion.applyExperience?.(patch);
                  setPendingSuggestion(null);
                }
              : undefined
          }
        />
      ) : null}

      {(rewriteResult || rewriteBusy) && draft ? (
        <RewriteModal
          originalContent={draft.content}
          result={rewriteResult}
          busy={rewriteBusy}
          onClose={() => setRewriteResult(null)}
          onApply={applyRewriteContent}
        />
      ) : null}

      {letterOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Nouvelle lettre de motivation"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={(event) => {
            if (event.target === event.currentTarget) setLetterOpen(false);
          }}
        >
          <Card className="max-h-[80vh] w-full max-w-lg overflow-auto">
            <CardHeader>
              <CardTitle>Lettre de motivation</CardTitle>
              <CardDescription>
                Une lettre liée à ce CV sera créée puis ouverte dans l&apos;éditeur.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              <Field label="Poste visé">
                <Input
                  aria-label="Poste visé"
                  value={letterForm.job_title}
                  onChange={(event) =>
                    setLetterForm((form) => ({ ...form, job_title: event.target.value }))
                  }
                  maxLength={120}
                  placeholder="Data Analyst"
                />
              </Field>
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="Entreprise">
                  <Input
                    aria-label="Entreprise"
                    value={letterForm.recipient_company}
                    onChange={(event) =>
                      setLetterForm((form) => ({
                        ...form,
                        recipient_company: event.target.value,
                      }))
                    }
                    maxLength={120}
                    placeholder="Acme"
                  />
                </Field>
                <Field label="Destinataire">
                  <Input
                    aria-label="Destinataire"
                    value={letterForm.recipient_name}
                    onChange={(event) =>
                      setLetterForm((form) => ({
                        ...form,
                        recipient_name: event.target.value,
                      }))
                    }
                    maxLength={120}
                    placeholder="Mme Martin"
                  />
                </Field>
              </div>
              <Field label="Ville">
                <Input
                  aria-label="Ville"
                  value={letterForm.city}
                  onChange={(event) =>
                    setLetterForm((form) => ({ ...form, city: event.target.value }))
                  }
                  maxLength={128}
                  placeholder="Lyon"
                />
              </Field>
              <div className="flex justify-end gap-2 pt-2">
                <Button
                  variant="secondary"
                  onClick={() => setLetterOpen(false)}
                  disabled={letterBusy}
                >
                  Annuler
                </Button>
                <Button
                  onClick={() => void createCoverLetter()}
                  disabled={letterBusy || !letterForm.job_title.trim()}
                >
                  {letterBusy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Mail className="h-4 w-4" />
                  )}
                  Créer et ouvrir
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {translateOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Traduire le CV"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={(event) => {
            if (event.target === event.currentTarget) setTranslateOpen(false);
          }}
        >
          <Card className="w-full max-w-md">
            <CardHeader>
              <CardTitle>Traduire le CV</CardTitle>
              <CardDescription>
                Une copie est créée ; le CV actuel reste inchangé.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <Field label="Langue cible">
                <select
                  aria-label="Langue cible"
                  className={selectClass}
                  value={translateTarget}
                  onChange={(event) =>
                    setTranslateTarget(event.target.value as CvLanguage)
                  }
                >
                  <option value="fr">Français</option>
                  <option value="en">English</option>
                </select>
              </Field>
              <div className="flex justify-end gap-2">
                <Button
                  variant="secondary"
                  onClick={() => setTranslateOpen(false)}
                  disabled={translateBusy}
                >
                  Annuler
                </Button>
                <Button
                  onClick={() => void runTranslate()}
                  disabled={translateBusy || translateTarget === draft?.language}
                >
                  {translateBusy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Languages className="h-4 w-4" />
                  )}
                  Traduire
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}

      {translatePreview ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Aperçu de la traduction"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={(event) => {
            if (event.target === event.currentTarget) setTranslatePreview(null);
          }}
        >
          <Card className="max-h-[80vh] w-full max-w-lg overflow-auto">
            <CardHeader>
              <CardTitle>Aperçu de la traduction</CardTitle>
              <CardDescription>
                Rien n&apos;est enregistré tant que vous n&apos;avez pas confirmé.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="whitespace-pre-wrap rounded-lg border border-border bg-background/40 p-3 text-sm text-foreground">
                {richTextToPlainText(translatePreview.content.summary) || "—"}
              </div>
              <ul className="space-y-1 text-sm text-muted">
                <li>{translatePreview.content.experiences.length} expérience(s)</li>
                <li>{translatePreview.content.education.length} formation(s)</li>
                <li>{translatePreview.content.skills.length} compétence(s)</li>
                <li>{translatePreview.content.languages.length} langue(s)</li>
              </ul>
              <div className="flex justify-end gap-2">
                <Button
                  variant="secondary"
                  onClick={() => setTranslatePreview(null)}
                  disabled={busy}
                >
                  Annuler
                </Button>
                <Button onClick={() => void createTranslatedResume()} disabled={busy}>
                  {busy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Download className="h-4 w-4" />
                  )}
                  Créer la version traduite
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
