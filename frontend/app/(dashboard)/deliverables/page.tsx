"use client";

import { Check, Download, FileOutput, Loader2, RefreshCw, ShieldCheck, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Skeleton,
} from "@/components/ui";
import {
  ApiError,
  api,
  downloadDeliverableBlob,
  type DeliverableDetail,
  type DeliverablePreview,
  type DeliverableSpec,
  type DeliverableSpecSource,
  type DeliverableSummary,
  type DeliverableTemplate,
  type DocumentItem,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { cn, formatDate } from "@/lib/utils";

const statusMeta: Record<string, { label: string; variant: "neutral" | "success" | "warning" | "danger" }> = {
  draft: { label: "Brouillon", variant: "neutral" },
  awaiting_approval: { label: "À valider", variant: "warning" },
  approved: { label: "Validé", variant: "success" },
  rejected: { label: "Rejeté", variant: "danger" },
};

const formatExt: Record<string, string> = {
  docx: ".docx",
  pdf: ".pdf",
  xlsx: ".xlsx",
  pptx: ".pptx",
};

const selectClass =
  "rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";
const textareaClass =
  "w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

function statusBadge(status: string) {
  const meta = statusMeta[status] ?? { label: status, variant: "neutral" as const };
  return <Badge variant={meta.variant}>{meta.label}</Badge>;
}

function initialEdits(spec: DeliverableSpec): Record<string, string> {
  const edits: Record<string, string> = {};
  for (const section of spec.sections) {
    if (section.kind === "sources") continue;
    if (section.kind === "bullets") {
      edits[section.key] = (section.bullets ?? []).join("\n");
    } else {
      edits[section.key] = section.body ?? "";
    }
  }
  return edits;
}

function slugify(title: string): string {
  return (
    title
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^0-9A-Za-z]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 80) || "livrable"
  );
}

export default function DeliverablesPage() {
  const [templates, setTemplates] = useState<DeliverableTemplate[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [deliverables, setDeliverables] = useState<DeliverableSummary[] | null>(null);
  const [detail, setDetail] = useState<DeliverableDetail | null>(null);
  const [preview, setPreview] = useState<DeliverablePreview | null>(null);
  const [previewVersion, setPreviewVersion] = useState<number | undefined>(undefined);

  const [title, setTitle] = useState("");
  const [templateKey, setTemplateKey] = useState("");
  const [format, setFormat] = useState("docx");
  const [instruction, setInstruction] = useState("");
  const [docIds, setDocIds] = useState<string[]>([]);

  const [regenTitle, setRegenTitle] = useState("");
  const [regenFormat, setRegenFormat] = useState("docx");
  const [regenInstruction, setRegenInstruction] = useState("");
  const [checkedSections, setCheckedSections] = useState<string[]>([]);
  const [edits, setEdits] = useState<Record<string, string>>({});

  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const role = getSession()?.role ?? "";
  const canWrite = ["owner", "admin", "collaborator"].includes(role);
  const canValidate = ["owner", "admin", "validator"].includes(role);
  const selectedTemplate = templates.find((template) => template.key === templateKey);

  const loadDeliverables = useCallback(async () => {
    try {
      const items = await api.listDeliverables();
      setDeliverables(items);
      return items;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les livrables."));
      setDeliverables([]);
      return [];
    }
  }, []);

  const openDeliverable = useCallback(
    async (deliverableId: string, version?: number) => {
      try {
        const [loaded, loadedPreview] = await Promise.all([
          api.getDeliverable(deliverableId),
          api.getDeliverablePreview(deliverableId, version),
        ]);
        setDetail(loaded);
        setPreview(loadedPreview);
        setPreviewVersion(loadedPreview.version_number);
        setRegenTitle(loaded.title);
        setRegenFormat(loadedPreview.format);
        setRegenInstruction("");
        setCheckedSections([]);
        setEdits(initialEdits(loadedPreview.spec));
      } catch (err) {
        setError(messageFor(err, "Impossible de charger le livrable."));
      }
    },
    [],
  );

  useEffect(() => {
    let active = true;
    api
      .listDeliverableTemplates()
      .then((items) => {
        if (!active) return;
        setTemplates(items);
        if (items.length > 0) {
          setTemplateKey(items[0].key);
          setFormat(items[0].formats.includes("docx") ? "docx" : items[0].formats[0]);
        }
      })
      .catch(() => undefined);
    api
      .listDocuments({ status: "ready", limit: 100 })
      .then((result) => {
        if (active) setDocuments(result.items);
      })
      .catch(() => undefined);
    void loadDeliverables().then((items) => {
      if (active && items.length > 0) void openDeliverable(items[0].id);
    });
    return () => {
      active = false;
    };
  }, [loadDeliverables, openDeliverable]);

  function pickTemplate(key: string) {
    setTemplateKey(key);
    const template = templates.find((item) => item.key === key);
    if (template) {
      setFormat(template.formats.includes("docx") ? "docx" : template.formats[0]);
    }
  }

  function toggleDocument(documentId: string) {
    setDocIds((prev) =>
      prev.includes(documentId)
        ? prev.filter((item) => item !== documentId)
        : [...prev, documentId],
    );
  }

  function toggleSection(key: string) {
    setCheckedSections((prev) =>
      prev.includes(key) ? prev.filter((item) => item !== key) : [...prev, key],
    );
  }

  async function createDeliverable(event: React.FormEvent) {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle || !templateKey || docIds.length === 0 || creating) return;
    setCreating(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.createDeliverable({
        title: cleanTitle,
        template_key: templateKey,
        format,
        instruction: instruction.trim() || undefined,
        document_ids: docIds,
      });
      setTitle("");
      setInstruction("");
      setDocIds([]);
      await loadDeliverables();
      await openDeliverable(created.id, created.current_version);
      setNotice(
        created.status === "awaiting_approval"
          ? "Livrable généré. Il attend une validation humaine avant diffusion."
          : "Livrable généré à partir des sources sélectionnées.",
      );
    } catch (err) {
      setError(messageFor(err, "La génération du livrable a échoué."));
    } finally {
      setCreating(false);
    }
  }

  async function regenerate(event: React.FormEvent) {
    event.preventDefault();
    if (!detail || busy) return;

    const originals = preview ? initialEdits(preview.spec) : {};
    const changedEdits: Record<string, string> = {};
    for (const [key, value] of Object.entries(edits)) {
      const clean = value.trim();
      if (clean && clean !== (originals[key] ?? "").trim()) {
        changedEdits[key] = clean;
      }
    }
    const cleanTitle = regenTitle.trim();
    const titleChanged = cleanTitle && cleanTitle !== detail.title;
    const formatChanged = regenFormat !== detail.format;
    const cleanInstruction = regenInstruction.trim();
    if (
      checkedSections.length === 0 &&
      Object.keys(changedEdits).length === 0 &&
      !titleChanged &&
      !formatChanged &&
      !cleanInstruction
    ) {
      setError("Modifiez le contenu, sélectionnez une section, ou changez le titre/format avant de régénérer.");
      return;
    }

    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await api.regenerateDeliverable(detail.id, {
        title: titleChanged ? cleanTitle : undefined,
        format: formatChanged ? regenFormat : undefined,
        instruction: cleanInstruction || undefined,
        section_keys: checkedSections.length > 0 ? checkedSections : undefined,
        edits: Object.keys(changedEdits).length > 0 ? changedEdits : undefined,
      });
      await loadDeliverables();
      await openDeliverable(updated.id, updated.current_version);
      setNotice(`Nouvelle version ${updated.current_version} générée.`);
    } catch (err) {
      setError(messageFor(err, "La régénération a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function validate(action: "approve" | "reject") {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated =
        action === "approve"
          ? await api.approveDeliverable(detail.id)
          : await api.rejectDeliverable(detail.id);
      await loadDeliverables();
      await openDeliverable(updated.id, updated.current_version);
      setNotice(
        action === "approve"
          ? "Livrable validé. Vous pouvez le télécharger."
          : "Livrable rejeté. Régénérez une nouvelle version si besoin.",
      );
    } catch (err) {
      setError(messageFor(err, "La validation a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function removeDeliverable() {
    if (!detail || busy) return;
    if (!window.confirm("Supprimer ce livrable et toutes ses versions ?")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteDeliverable(detail.id);
      setDetail(null);
      setPreview(null);
      const items = await loadDeliverables();
      if (items.length > 0) await openDeliverable(items[0].id);
    } catch (err) {
      setError(messageFor(err, "La suppression a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function download(version?: number) {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadDeliverableBlob(detail.id, version);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      const target = version ?? detail.current_version;
      const targetFormat =
        detail.versions.find((item) => item.version_number === target)?.format ?? detail.format;
      anchor.href = url;
      anchor.download = `${slugify(detail.title)}-v${target}${formatExt[targetFormat] ?? ""}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(messageFor(err, "Le téléchargement a échoué."));
    } finally {
      setBusy(false);
    }
  }

  const currentVersion = detail?.versions.find(
    (item) => item.version_number === previewVersion,
  );
  const detailTemplate = detail
    ? templates.find((template) => template.key === detail.template_key)
    : undefined;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Livrables</h1>
          <p className="mt-1 text-sm text-muted">
            Générez des documents professionnels (DOCX, PDF, XLSX, PPTX) à partir de vos
            documents. Les chiffres proviennent de calculs déterministes, jamais d&apos;estimations.
          </p>
        </div>
        <Badge variant="violet">{templates.length} modèles</Badge>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <FileOutput className="h-4 w-4 text-violet" />
              Nouveau livrable
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createDeliverable} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-3">
                <div className="space-y-1.5">
                  <label htmlFor="deliverable-title" className="text-sm font-medium">Titre</label>
                  <Input
                    id="deliverable-title"
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                    placeholder="Ex. : Synthèse des revenus 2026"
                    autoComplete="off"
                  />
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="deliverable-template" className="text-sm font-medium">Modèle</label>
                  <select
                    id="deliverable-template"
                    className={selectClass}
                    value={templateKey}
                    onChange={(event) => pickTemplate(event.target.value)}
                  >
                    {templates.map((template) => (
                      <option key={template.key} value={template.key}>
                        {template.name}
                        {template.requires_approval ? " (validation requise)" : ""}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="space-y-1.5">
                  <label htmlFor="deliverable-format" className="text-sm font-medium">Format</label>
                  <select
                    id="deliverable-format"
                    className={selectClass}
                    value={format}
                    onChange={(event) => setFormat(event.target.value)}
                  >
                    {(selectedTemplate?.formats ?? ["docx", "pdf", "xlsx", "pptx"]).map((fmt) => (
                      <option key={fmt} value={fmt}>{fmt.toUpperCase()}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="space-y-1.5">
                <label htmlFor="deliverable-instruction" className="text-sm font-medium">
                  Instruction (facultatif)
                </label>
                <textarea
                  id="deliverable-instruction"
                  value={instruction}
                  onChange={(event) => setInstruction(event.target.value)}
                  rows={2}
                  placeholder="Ex. : Mettre en avant la progression des revenus et les sources tabulaires."
                  className={textareaClass}
                />
              </div>

              {selectedTemplate ? (
                <p className="text-xs text-muted">
                  {selectedTemplate.description} Sections :{" "}
                  {selectedTemplate.sections.map((section) => section.heading).join(" · ")}.
                </p>
              ) : null}

              <div className="space-y-2">
                <p className="text-sm font-medium">
                  Documents sources ({docIds.length} sélectionné{docIds.length > 1 ? "s" : ""})
                </p>
                {documents.length === 0 ? (
                  <p className="text-sm text-muted">
                    Aucun document prêt. Importez et indexez d&apos;abord un document dans l&apos;onglet Documents.
                  </p>
                ) : (
                  <div className="grid gap-1 sm:grid-cols-2">
                    {documents.map((document) => (
                      <label
                        key={document.id}
                        className="flex items-center gap-2 rounded-md border border-border/60 px-2 py-1.5 text-sm"
                      >
                        <input
                          type="checkbox"
                          checked={docIds.includes(document.id)}
                          onChange={() => toggleDocument(document.id)}
                          className="h-4 w-4"
                        />
                        <span className="truncate">{document.title}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>

              <div className="flex justify-end">
                <Button type="submit" disabled={creating || !title.trim() || docIds.length === 0}>
                  {creating ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileOutput className="h-4 w-4" />}
                  Générer le livrable
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : (
        <Alert variant="info">
          Votre rôle permet de consulter les livrables, mais pas d&apos;en générer.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Livrables</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {deliverables === null ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : deliverables.length === 0 ? (
              <p className="p-3 text-sm text-muted">Aucun livrable pour le moment.</p>
            ) : (
              deliverables.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void openDeliverable(item.id)}
                  className={cn(
                    "w-full rounded-md px-2 py-2 text-left",
                    detail?.id === item.id ? "bg-primary/10" : "hover:bg-background/60",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <p className="line-clamp-2 text-sm font-medium">{item.title}</p>
                    {statusBadge(item.status)}
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {item.format.toUpperCase()} · v{item.current_version} · {formatDate(item.created_at)}
                  </p>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="min-h-[480px]">
          <CardHeader className="border-b border-border/70">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">
                {detail ? detail.title : "Sélectionnez un livrable"}
              </CardTitle>
              {detail ? statusBadge(detail.status) : null}
            </div>
            {detail ? (
              <p className="text-xs text-muted">
                Modèle {detail.template_key} v{detail.template_version} · {detail.format.toUpperCase()} ·{" "}
                {detail.source_document_ids.length} source(s)
                {detail.instruction ? ` · Consigne : ${detail.instruction}` : ""}
              </p>
            ) : null}
          </CardHeader>
          <CardContent className="space-y-4 py-4">
            {!detail || !preview ? (
              <p className="text-sm text-muted">
                Choisissez un livrable dans la liste ou générez-en un nouveau.
              </p>
            ) : (
              <>
                <div className="flex flex-wrap items-center gap-2">
                  <Button size="sm" onClick={() => void download(previewVersion)} disabled={busy}>
                    <Download className="h-4 w-4" />
                    Télécharger v{previewVersion}
                  </Button>
                  {detail.status === "awaiting_approval" ? (
                    canValidate ? (
                      <>
                        <Button size="sm" variant="secondary" onClick={() => void validate("approve")} disabled={busy}>
                          <Check className="h-4 w-4" /> Approuver
                        </Button>
                        <Button size="sm" variant="secondary" onClick={() => void validate("reject")} disabled={busy}>
                          <X className="h-4 w-4" /> Rejeter
                        </Button>
                      </>
                    ) : (
                      <Badge variant="warning">
                        <ShieldCheck className="h-3.5 w-3.5" /> Validation réservée aux validateurs
                      </Badge>
                    )
                  ) : null}
                  {canWrite ? (
                    <Button size="sm" variant="ghost" onClick={() => void removeDeliverable()} disabled={busy}>
                      <Trash2 className="h-4 w-4" /> Supprimer
                    </Button>
                  ) : null}
                </div>

                <div className="space-y-2">
                  <p className="text-sm font-medium">Versions</p>
                  <div className="space-y-1">
                    {[...detail.versions].reverse().map((version) => (
                      <button
                        key={version.id}
                        type="button"
                        onClick={() => void openDeliverable(detail.id, version.version_number)}
                        className={cn(
                          "flex w-full flex-wrap items-center gap-2 rounded-md border border-border/60 px-2 py-1.5 text-left text-sm",
                          previewVersion === version.version_number
                            ? "bg-primary/10"
                            : "hover:bg-background/60",
                        )}
                      >
                        <span className="font-medium">v{version.version_number}</span>
                        <Badge variant="neutral">{version.format.toUpperCase()}</Badge>
                        {statusBadge(version.status)}
                        <span className="text-xs text-muted">
                          {(version.size_bytes / 1024).toFixed(1)} Ko · {formatDate(version.created_at)} · sha{" "}
                          {version.checksum.slice(0, 8)}
                        </span>
                        <span className="text-xs text-muted">
                          {version.provider} · {version.model}
                          {typeof version.parameters.mode === "string"
                            ? ` · ${version.parameters.mode}`
                            : ""}
                        </span>
                      </button>
                    ))}
                  </div>
                  {currentVersion?.reviewed_at ? (
                    <p className="text-xs text-muted">
                      Revu le {formatDate(currentVersion.reviewed_at)} par {currentVersion.reviewed_by}
                    </p>
                  ) : null}
                </div>

                <div className="space-y-4 rounded-lg border border-border/70 bg-background/50 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="text-sm font-medium">Aperçu — v{preview.version_number}</p>
                    <span className="text-xs text-muted">
                      {preview.spec.generator.provider} · {preview.spec.generator.model} ·{" "}
                      {preview.spec.source_document_count} document(s) source(s)
                    </span>
                  </div>
                  <PreviewSpec spec={preview.spec} />
                </div>

                {canWrite && previewVersion !== detail.current_version ? (
                  <Alert variant="info">
                    Vous visualisez une ancienne version (v{previewVersion}). La régénération
                    s&apos;applique à la version courante v{detail.current_version} : sélectionnez-la pour modifier le contenu.
                  </Alert>
                ) : null}

                {canWrite && previewVersion === detail.current_version ? (
                  <form onSubmit={regenerate} className="space-y-3 rounded-lg border border-border/70 p-4">
                    <p className="flex items-center gap-2 text-sm font-medium">
                      <RefreshCw className="h-4 w-4 text-violet" />
                      Modifier et régénérer (nouvelle version)
                    </p>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <div className="space-y-1.5">
                        <label htmlFor="regen-title" className="text-sm font-medium">Titre</label>
                        <Input
                          id="regen-title"
                          value={regenTitle}
                          onChange={(event) => setRegenTitle(event.target.value)}
                          autoComplete="off"
                        />
                      </div>
                      <div className="space-y-1.5">
                        <label htmlFor="regen-format" className="text-sm font-medium">Format</label>
                        <select
                          id="regen-format"
                          className={selectClass}
                          value={regenFormat}
                          onChange={(event) => setRegenFormat(event.target.value)}
                        >
                          {(detailTemplate?.formats ?? ["docx", "pdf", "xlsx", "pptx"]).map((fmt) => (
                            <option key={fmt} value={fmt}>{fmt.toUpperCase()}</option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <div className="space-y-1.5">
                      <label htmlFor="regen-instruction" className="text-sm font-medium">
                        Nouvelle consigne (optionnel)
                      </label>
                      <textarea
                        id="regen-instruction"
                        value={regenInstruction}
                        onChange={(event) => setRegenInstruction(event.target.value)}
                        rows={2}
                        placeholder="Laissez vide pour conserver la consigne actuelle."
                        className={textareaClass}
                      />
                    </div>

                    <div className="space-y-2">
                      <p className="text-sm font-medium">Sections à régénérer</p>
                      <div className="flex flex-wrap gap-2">
                        {preview.spec.sections.map((section) => (
                          <label
                            key={section.key}
                            className="flex items-center gap-1.5 rounded-md border border-border/60 px-2 py-1 text-sm"
                          >
                            <input
                              type="checkbox"
                              checked={checkedSections.includes(section.key)}
                              onChange={() => toggleSection(section.key)}
                              className="h-4 w-4"
                            />
                            {section.heading}
                          </label>
                        ))}
                      </div>
                      <p className="text-xs text-muted">
                        Sans sélection, toutes les sections sont régénérées depuis les sources.
                      </p>
                    </div>

                    <div className="space-y-3">
                      <p className="text-sm font-medium">Éditions manuelles</p>
                      {preview.spec.sections
                        .filter((section) => section.kind !== "sources")
                        .map((section) => (
                          <div key={section.key} className="space-y-1.5">
                            <label htmlFor={`edit-${section.key}`} className="text-sm">
                              {section.heading}
                              <span className="ml-1 text-xs text-muted">
                                ({section.kind === "bullets" ? "un point par ligne" : "texte"})
                              </span>
                            </label>
                            <textarea
                              id={`edit-${section.key}`}
                              value={edits[section.key] ?? ""}
                              onChange={(event) =>
                                setEdits((prev) => ({ ...prev, [section.key]: event.target.value }))
                              }
                              rows={section.kind === "bullets" ? 4 : 3}
                              className={textareaClass}
                            />
                          </div>
                        ))}
                    </div>

                    <div className="flex justify-end">
                      <Button type="submit" disabled={busy}>
                        {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                        Régénérer
                      </Button>
                    </div>
                  </form>
                ) : null}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function PreviewSpec({ spec }: { spec: DeliverableSpec }) {
  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold">{spec.title}</h2>
        <p className="text-xs text-muted">
          {spec.template.name} v{spec.template.version}
          {spec.instruction ? ` · Consigne : ${spec.instruction}` : ""}
        </p>
      </div>
      {spec.sections.map((section) => (
        <section key={section.key} className="space-y-2">
          <h3 className="text-sm font-semibold">{section.heading}</h3>
          {section.kind === "paragraph" ? (
            <p className="whitespace-pre-wrap text-sm leading-relaxed">
              {section.body ?? "Aucun contenu dans cette section."}
            </p>
          ) : null}
          {section.kind === "bullets" ? (
            <ul className="list-disc space-y-1 pl-5 text-sm leading-relaxed">
              {(section.bullets ?? []).map((bullet, index) => (
                <li key={index}>{bullet}</li>
              ))}
            </ul>
          ) : null}
          {section.kind === "table" ? (
            section.columns && section.columns.length > 0 ? (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-sm">
                  <thead>
                    <tr>
                      {section.columns.map((column) => (
                        <th
                          key={column}
                          className="border border-border/60 bg-surface/60 px-2 py-1 text-left font-medium"
                        >
                          {column}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(section.rows ?? []).map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, cellIndex) => (
                          <td key={cellIndex} className="border border-border/60 px-2 py-1">
                            {cell === null || cell === undefined ? "—" : String(cell)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="text-sm text-muted">{section.body}</p>
            )
          ) : null}
          {section.kind === "sources" ? <SourcesList sources={spec.sources} /> : null}
        </section>
      ))}
    </div>
  );
}

function SourcesList({ sources }: { sources: DeliverableSpecSource[] }) {
  if (sources.length === 0) {
    return <p className="text-sm text-muted">Aucune source associée à cette version.</p>;
  }
  return (
    <div className="space-y-2">
      {sources.map((source) => (
        <div key={source.index} className="rounded-md border border-border/60 bg-surface/60 p-2">
          <div className="flex flex-wrap items-center gap-1">
            <Badge variant="teal">
              [{source.index}] {source.document_title}
            </Badge>
            {source.page_number ? <Badge variant="neutral">page {source.page_number}</Badge> : null}
            {source.sheet_name ? <Badge variant="neutral">feuille {source.sheet_name}</Badge> : null}
            <span className="text-[11px] text-muted">score {source.score.toFixed(2)}</span>
          </div>
          <p className="mt-1 line-clamp-3 text-xs text-muted">{source.snippet}</p>
        </div>
      ))}
    </div>
  );
}
