"use client";

import {
  Check,
  Copy,
  Download,
  FileDown,
  Loader2,
  Mail,
  Plus,
  Sparkles,
  Trash2,
} from "lucide-react";
import { type ReactNode, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";

import {
  Alert,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Skeleton,
} from "@/components/ui";
import { ApiError } from "@/lib/api";
import {
  coverLettersApi,
  type CoverLetter,
  type CoverLetterDraft,
  type CoverLetterSummary,
} from "@/lib/cover-letter-api";
import {
  cvApi,
  type CvExportFormat,
  type ResumeSummary,
} from "@/lib/cv-api";
import { slugify } from "@/lib/cv-templates";
import { cn, formatDate } from "@/lib/utils";

const selectClass =
  "h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground outline-none focus-visible:ring-2 focus-visible:ring-blue";
const textareaClass =
  "w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  return fallback;
}

function toDraft(letter: CoverLetter): CoverLetterDraft {
  return {
    title: letter.title,
    recipient_name: letter.recipient_name,
    recipient_company: letter.recipient_company,
    recipient_address: letter.recipient_address,
    job_title: letter.job_title,
    city: letter.city,
    body: letter.body,
    resume_id: letter.resume_id,
    language: letter.language,
  };
}

function summaryOf(letter: CoverLetter): CoverLetterSummary {
  return {
    id: letter.id,
    title: letter.title,
    job_title: letter.job_title,
    updated_at: letter.updated_at,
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

export default function CoverLettersPage() {
  return (
    <Suspense fallback={<Skeleton className="h-96 w-full" />}>
      <CoverLettersPageContent />
    </Suspense>
  );
}

function CoverLettersPageContent() {
  const searchParams = useSearchParams();
  const requestedId = searchParams.get("letter");
  const [summaries, setSummaries] = useState<CoverLetterSummary[] | null>(null);
  const [resumes, setResumes] = useState<ResumeSummary[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [letter, setLetter] = useState<CoverLetter | null>(null);
  const [draft, setDraft] = useState<CoverLetterDraft | null>(null);
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState(false);
  const [saveState, setSaveState] = useState<"idle" | "saving" | "saved">("idle");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [aiSuggestion, setAiSuggestion] = useState<string | null>(null);
  const [aiBusy, setAiBusy] = useState(false);

  const loadedRef = useRef<string | null>(null);
  const lastSavedRef = useRef<string | null>(null);

  const openLetter = useCallback(async (id: string) => {
    loadedRef.current = null;
    setSelectedId(id);
    setLoading(true);
    setSaveState("idle");
    setError(null);
    try {
      const data = await coverLettersApi.get(id);
      const nextDraft = toDraft(data);
      lastSavedRef.current = JSON.stringify(nextDraft);
      setLetter(data);
      setDraft(nextDraft);
      loadedRef.current = id;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger cette lettre."));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    coverLettersApi
      .list()
      .then((items) => {
        if (cancelled) return;
        setSummaries(items);
        const target = requestedId
          ? items.find((item) => item.id === requestedId) ?? items[0]
          : items[0];
        if (target) void openLetter(target.id);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(messageFor(err, "Impossible de charger vos lettres."));
      });
    return () => {
      cancelled = true;
    };
  }, [openLetter, requestedId]);

  // Le CV lié est optionnel et son chargement ne bloque jamais l'éditeur.
  useEffect(() => {
    let cancelled = false;
    cvApi
      .list()
      .then((items) => {
        if (!cancelled) setResumes(items);
      })
      .catch(() => {
        if (!cancelled) setResumes([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!draft || !selectedId || loadedRef.current !== selectedId || busy) return;
    const serialized = JSON.stringify(draft);
    if (lastSavedRef.current === serialized) return;
    setSaveState("saving");
    const timer = setTimeout(async () => {
      try {
        const saved = await coverLettersApi.update(selectedId, draft);
        lastSavedRef.current = serialized;
        setLetter(saved);
        setSaveState("saved");
        setSummaries((items) =>
          (items ?? []).map((item) => (item.id === saved.id ? summaryOf(saved) : item)),
        );
      } catch (err) {
        setSaveState("idle");
        setError(messageFor(err, "Enregistrement impossible. Vérifiez les champs."));
      }
    }, 800);
    return () => clearTimeout(timer);
  }, [draft, selectedId, busy]);

  const clearMessages = () => {
    setError(null);
    setNotice(null);
  };

  const selectCreated = (created: CoverLetter) => {
    const nextDraft = toDraft(created);
    lastSavedRef.current = JSON.stringify(nextDraft);
    setSummaries((items) => [summaryOf(created), ...(items ?? [])]);
    setLetter(created);
    setDraft(nextDraft);
    setSelectedId(created.id);
    loadedRef.current = created.id;
    setSaveState("saved");
  };

  const createLetter = async () => {
    clearMessages();
    setBusy(true);
    try {
      const created = await coverLettersApi.create({ title: "Lettre de motivation" });
      selectCreated(created);
      setNotice("Nouvelle lettre créée. Personnalisez-la à votre image.");
    } catch (err) {
      setError(messageFor(err, "Création impossible."));
    } finally {
      setBusy(false);
    }
  };

  const duplicateLetter = async (id: string) => {
    clearMessages();
    setBusy(true);
    try {
      const created = await coverLettersApi.duplicate(id);
      selectCreated(created);
      setNotice("Lettre dupliquée.");
    } catch (err) {
      setError(messageFor(err, "Duplication impossible."));
    } finally {
      setBusy(false);
    }
  };

  const removeLetter = async (id: string) => {
    if (!window.confirm("Supprimer cette lettre ? Cette action est définitive.")) return;
    clearMessages();
    setBusy(true);
    try {
      await coverLettersApi.remove(id);
      const next = (summaries ?? []).filter((item) => item.id !== id);
      setSummaries(next);
      if (selectedId === id) {
        if (next[0]) {
          await openLetter(next[0].id);
        } else {
          setSelectedId(null);
          setLetter(null);
          setDraft(null);
          loadedRef.current = null;
        }
      }
      setNotice("Lettre supprimée.");
    } catch (err) {
      setError(messageFor(err, "Suppression impossible."));
    } finally {
      setBusy(false);
    }
  };

  const updateDraft = (patch: Partial<CoverLetterDraft>) =>
    setDraft((current) => (current ? { ...current, ...patch } : current));

  // L'héritage de langue backend n'a lieu qu'à la création avec resume_id ;
  // l'UI créant sans CV lié, rattraper la langue du CV choisi à la liaison.
  // Les résumés de liste ne portent pas `language` : lecture via cvApi.get.
  // Délier (sélection vide) laisse la langue inchangée.
  const linkResume = (resumeId: string | null) => {
    if (!resumeId) {
      updateDraft({ resume_id: null });
      return;
    }
    updateDraft({ resume_id: resumeId });
    void cvApi
      .get(resumeId)
      .then((resume) =>
        setDraft((current) =>
          current && current.resume_id === resumeId
            ? { ...current, language: resume.language }
            : current,
        ),
      )
      .catch(() => {
        // La liaison reste appliquée ; la langue reprendra celle du serveur au prochain chargement.
      });
  };

  const generateWithAi = async () => {
    if (!draft) return;
    clearMessages();
    setAiBusy(true);
    try {
      const result = await cvApi.suggestAi({
        kind: "cover_letter",
        language: draft.language,
        current_text: draft.body,
        resume_id: draft.resume_id ?? undefined,
        context: {
          recipient_name: draft.recipient_name,
          recipient_company: draft.recipient_company,
          recipient_address: draft.recipient_address,
          job_title: draft.job_title,
          city: draft.city,
        },
      });
      setAiSuggestion(result.text);
    } catch (err) {
      setError(
        messageFor(err, "Le service d'IA est momentanément indisponible."),
      );
    } finally {
      setAiBusy(false);
    }
  };

  const handleExport = async (format: CvExportFormat) => {
    if (!letter) return;
    clearMessages();
    setBusy(true);
    try {
      const blob = await coverLettersApi.exportBlob(letter.id, format);
      saveBlob(blob, `${slugify(draft?.title || "lettre")}.${format}`);
      setNotice(`Export ${format.toUpperCase()} téléchargé.`);
    } catch (err) {
      setError(messageFor(err, "Export impossible."));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="flex items-start gap-3">
          <span className="mt-0.5 flex h-10 w-10 items-center justify-center rounded-lg bg-blue/10 text-blue">
            <Mail className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-2xl font-semibold tracking-tight text-foreground">
              Lettres de motivation
            </h1>
            <p className="mt-1 text-sm text-muted">
              Créez, personnalisez et exportez vos lettres. Elles sont enregistrées
              automatiquement.
            </p>
          </div>
        </div>
        <Button variant="secondary" onClick={() => void createLetter()} disabled={busy}>
          <Plus className="h-4 w-4" />
          Nouvelle lettre
        </Button>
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

      {summaries === null ? (
        <div className="grid gap-6 xl:grid-cols-[220px_minmax(0,1fr)]">
          <Skeleton className="h-48 w-full" />
          <Skeleton className="h-96 w-full" />
        </div>
      ) : summaries.length === 0 ? (
        <Card className="flex flex-col items-center justify-center gap-3 px-6 py-16 text-center">
          <span className="flex h-14 w-14 items-center justify-center rounded-full bg-blue/10 text-blue">
            <Mail className="h-7 w-7" />
          </span>
          <CardTitle>Créez votre première lettre</CardTitle>
          <CardDescription className="max-w-md">
            Partez d&apos;une page blanche, rédigez votre lettre puis exportez-la en PDF ou
            DOCX. Vous pourrez aussi la générer avec l&apos;aide de l&apos;IA à partir d&apos;un CV
            lié.
          </CardDescription>
          <Button className="mt-2" onClick={() => void createLetter()} disabled={busy}>
            <Plus className="h-4 w-4" />
            Créer une lettre
          </Button>
        </Card>
      ) : (
        <div className="grid gap-6 xl:grid-cols-[220px_minmax(0,1fr)]">
          <Card className="h-fit">
            <CardHeader>
              <CardTitle>Mes lettres</CardTitle>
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
                    onClick={() => void openLetter(item.id)}
                    className="w-full text-left"
                  >
                    <span className="block truncate text-sm font-medium text-foreground">
                      {item.title}
                    </span>
                    {item.job_title ? (
                      <span className="mt-0.5 block truncate text-xs text-muted">
                        {item.job_title}
                      </span>
                    ) : null}
                    <span className="mt-1 block text-xs text-muted">
                      Modifiée le {formatDate(item.updated_at)}
                    </span>
                  </button>
                  <div className="mt-2 flex gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void duplicateLetter(item.id)}
                      disabled={busy}
                      aria-label={`Dupliquer ${item.title}`}
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => void removeLetter(item.id)}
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

          {loading || !draft ? (
            <Skeleton className="h-96 w-full" />
          ) : (
            <div className="space-y-4">
              <Card className="p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
                  <Field label="Titre" className="flex-1">
                    <Input
                      aria-label="Titre"
                      value={draft.title}
                      onChange={(event) =>
                        updateDraft({ title: event.target.value })
                      }
                      maxLength={120}
                    />
                  </Field>
                  <div className="flex items-center gap-2 pb-2 text-xs text-muted">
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
              </Card>

              <Card className="p-5">
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="Nom du destinataire">
                    <Input
                      aria-label="Nom du destinataire"
                      value={draft.recipient_name}
                      onChange={(event) =>
                        updateDraft({ recipient_name: event.target.value })
                      }
                      maxLength={120}
                      placeholder="Mme Martin"
                    />
                  </Field>
                  <Field label="Entreprise">
                    <Input
                      aria-label="Entreprise"
                      value={draft.recipient_company}
                      onChange={(event) =>
                        updateDraft({ recipient_company: event.target.value })
                      }
                      maxLength={120}
                      placeholder="Acme"
                    />
                  </Field>
                  <Field label="Adresse du destinataire" className="sm:col-span-2">
                    <Input
                      aria-label="Adresse du destinataire"
                      value={draft.recipient_address}
                      onChange={(event) =>
                        updateDraft({ recipient_address: event.target.value })
                      }
                      maxLength={255}
                      placeholder="10 rue de la Paix, 75002 Paris"
                    />
                  </Field>
                  <Field label="Poste visé">
                    <Input
                      aria-label="Poste visé"
                      value={draft.job_title}
                      onChange={(event) =>
                        updateDraft({ job_title: event.target.value })
                      }
                      maxLength={120}
                      placeholder="Data Analyst"
                    />
                  </Field>
                  <Field label="Ville">
                    <Input
                      aria-label="Ville"
                      value={draft.city}
                      onChange={(event) => updateDraft({ city: event.target.value })}
                      maxLength={128}
                      placeholder="Lyon"
                    />
                  </Field>
                  <Field label="CV lié" className="sm:col-span-2">
                    <select
                      aria-label="CV lié"
                      className={selectClass}
                      value={draft.resume_id ?? ""}
                      onChange={(event) =>
                        linkResume(event.target.value || null)
                      }
                    >
                      <option value="">Aucun CV lié</option>
                      {resumes.map((resume) => (
                        <option key={resume.id} value={resume.id}>
                          {resume.title}
                        </option>
                      ))}
                    </select>
                  </Field>
                </div>

                <div className="mt-4 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <Label>Corps de la lettre</Label>
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void generateWithAi()}
                      disabled={aiBusy || busy}
                      aria-label="Générer avec l'IA"
                    >
                      {aiBusy ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Sparkles className="h-4 w-4" />
                      )}
                      Générer avec l&apos;IA
                    </Button>
                  </div>
                  <textarea
                    aria-label="Corps de la lettre"
                    className={cn(textareaClass, "min-h-[320px]")}
                    value={draft.body}
                    onChange={(event) => updateDraft({ body: event.target.value })}
                    maxLength={10000}
                    placeholder="Madame, Monsieur,…"
                  />
                </div>

                <div className="mt-4 flex flex-wrap gap-2">
                  <Button onClick={() => void handleExport("pdf")} disabled={busy}>
                    <Download className="h-4 w-4" />
                    Télécharger (PDF)
                  </Button>
                  <Button
                    variant="navy"
                    onClick={() => void handleExport("docx")}
                    disabled={busy}
                  >
                    <FileDown className="h-4 w-4" />
                    DOCX
                  </Button>
                </div>
              </Card>
            </div>
          )}
        </div>
      )}

      {aiSuggestion !== null ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Suggestion IA"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          onClick={(event) => {
            if (event.target === event.currentTarget) setAiSuggestion(null);
          }}
        >
          <Card className="max-h-[80vh] w-full max-w-lg overflow-auto">
            <CardHeader>
              <CardTitle>Suggestion IA</CardTitle>
              <CardDescription>
                Rien n&apos;est appliqué tant que vous n&apos;avez pas cliqué sur « Utiliser ».
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="whitespace-pre-wrap rounded-lg border border-border bg-background/40 p-3 text-sm text-foreground">
                {aiSuggestion}
              </div>
              <div className="flex justify-end gap-2">
                <Button variant="secondary" onClick={() => setAiSuggestion(null)}>
                  Ignorer
                </Button>
                <Button
                  onClick={() => {
                    updateDraft({ body: aiSuggestion });
                    setAiSuggestion(null);
                  }}
                >
                  Utiliser
                </Button>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
