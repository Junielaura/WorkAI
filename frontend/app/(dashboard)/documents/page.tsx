"use client";

import {
  Download,
  FileText,
  FileUp,
  FolderPlus,
  Loader2,
  RefreshCw,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Skeleton,
} from "@/components/ui";
import {
  ApiError,
  api,
  downloadDocumentBlob,
  type Collection,
  type DocumentChunk,
  type DocumentItem,
  type DocumentVersion,
  type SearchResponse,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { cn, formatBytes, formatDate } from "@/lib/utils";

const statusLabels: Record<string, string> = {
  received: "Reçu",
  validating: "Validation",
  processing: "Traitement",
  indexing: "Indexation",
  ready: "Prêt",
  failed: "Échec",
  cancelled: "Annulé",
  needs_review: "À vérifier",
};

const statusVariants: Record<
  string,
  "neutral" | "blue" | "teal" | "violet" | "success" | "warning" | "danger"
> = {
  received: "neutral",
  validating: "blue",
  processing: "warning",
  indexing: "violet",
  ready: "success",
  failed: "danger",
  cancelled: "neutral",
  needs_review: "warning",
};

const documentTypeLabels: Record<string, string> = {
  report: "Rapport",
  invoice: "Facture",
  data_table: "Tableau de données",
  meeting_notes: "Compte rendu",
  administrative: "Administratif",
  other: "Autre",
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 413) return "Fichier trop volumineux.";
    if (err.status === 415) return "Format non pris en charge (PDF, DOCX, XLSX, CSV).";
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

export default function DocumentsPage() {
  const [documents, setDocuments] = useState<DocumentItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [collectionFilter, setCollectionFilter] = useState("");
  const [titleSearch, setTitleSearch] = useState("");
  const [appliedTitle, setAppliedTitle] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploadCollection, setUploadCollection] = useState("");
  const [newCollectionName, setNewCollectionName] = useState("");
  const [creatingCollection, setCreatingCollection] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResponse | null>(null);
  const [searching, setSearching] = useState(false);

  const [selected, setSelected] = useState<DocumentItem | null>(null);
  const [chunks, setChunks] = useState<DocumentChunk[] | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[] | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [busyId, setBusyId] = useState<string | null>(null);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const versionInputRef = useRef<HTMLInputElement>(null);

  const role = getSession()?.role ?? "";
  const canWrite = ["owner", "admin", "collaborator"].includes(role);

  const loadCollections = useCallback(async () => {
    try {
      setCollections(await api.listCollections());
    } catch {
      /* non-blocking */
    }
  }, []);

  const loadDocuments = useCallback(async () => {
    setError(null);
    try {
      const data = await api.listDocuments({
        status: statusFilter || undefined,
        collectionId: collectionFilter || undefined,
        q: appliedTitle || undefined,
        limit: 50,
      });
      setDocuments(data.items);
      setTotal(data.total);
    } catch (err) {
      setDocuments([]);
      setError(messageFor(err, "Impossible de charger les documents."));
    }
  }, [statusFilter, collectionFilter, appliedTitle]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    void loadCollections();
  }, [loadCollections]);

  async function openDetail(doc: DocumentItem) {
    setSelected(doc);
    setDetailLoading(true);
    setChunks(null);
    setVersions(null);
    try {
      const [chunkPage, versionList] = await Promise.all([
        api.listChunks(doc.id, { limit: 20 }),
        api.listVersions(doc.id),
      ]);
      setChunks(chunkPage.items);
      setVersions(versionList);
    } catch (err) {
      setError(messageFor(err, "Impossible de charger le détail du document."));
    } finally {
      setDetailLoading(false);
    }
  }

  async function waitForReady(doc: DocumentItem): Promise<DocumentItem> {
    let current = doc;
    const pending = ["received", "validating", "processing", "indexing"];
    for (let attempt = 0; attempt < 10 && pending.includes(current.status); attempt += 1) {
      await new Promise((resolve) => setTimeout(resolve, 1500));
      try {
        current = await api.getDocument(doc.id);
      } catch {
        break;
      }
    }
    return current;
  }

  async function onFileSelected(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setError(null);
    setNotice(null);
    setUploading(true);
    try {
      const created = await api.uploadDocument(file, {
        title: uploadTitle.trim() || undefined,
        collectionId: uploadCollection || undefined,
      });
      const doc = await waitForReady(created);
      if (doc.status === "failed") {
        setError(doc.error_message ?? "Le document n'a pas pu être traité.");
      } else {
        setNotice(`« ${doc.title} » importé : ${doc.chunk_count} segments indexés.`);
      }
      setUploadTitle("");
      await loadDocuments();
      await openDetail(doc);
    } catch (err) {
      setError(messageFor(err, "Import impossible."));
    } finally {
      setUploading(false);
    }
  }

  async function onVersionSelected(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !selected) return;
    setBusyId(selected.id);
    setError(null);
    try {
      const created = await api.uploadVersion(selected.id, file);
      const updated = await waitForReady(created);
      await loadDocuments();
      await openDetail(updated);
      setNotice("Nouvelle version traitée.");
    } catch (err) {
      setError(messageFor(err, "Ajout de version impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onCreateCollection(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const name = newCollectionName.trim();
    if (!name) return;
    setCreatingCollection(true);
    setError(null);
    try {
      const created = await api.createCollection(name);
      setNewCollectionName("");
      await loadCollections();
      setUploadCollection(created.id);
      setNotice(`Dossier « ${created.name} » créé.`);
    } catch (err) {
      setError(messageFor(err, "Création du dossier impossible."));
    } finally {
      setCreatingCollection(false);
    }
  }

  async function onSearch(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = searchQuery.trim();
    if (!query) {
      setSearchResults(null);
      return;
    }
    setSearching(true);
    setError(null);
    try {
      setSearchResults(await api.searchDocuments(query, 12));
    } catch (err) {
      setError(messageFor(err, "Recherche impossible."));
    } finally {
      setSearching(false);
    }
  }

  async function onDelete(doc: DocumentItem) {
    if (!window.confirm(`Supprimer « ${doc.title} » et ses versions ?`)) return;
    setBusyId(doc.id);
    setError(null);
    try {
      await api.deleteDocument(doc.id);
      if (selected?.id === doc.id) {
        setSelected(null);
        setChunks(null);
        setVersions(null);
      }
      await loadDocuments();
      setNotice("Document supprimé.");
    } catch (err) {
      setError(messageFor(err, "Suppression impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onReindex(doc: DocumentItem) {
    setBusyId(doc.id);
    setError(null);
    try {
      const updated = await api.reindexDocument(doc.id);
      await loadDocuments();
      if (selected?.id === doc.id) await openDetail(updated);
      setNotice("Réindexation terminée.");
    } catch (err) {
      setError(messageFor(err, "Réindexation impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onClassify(doc: DocumentItem, documentType: string) {
    setBusyId(doc.id);
    setError(null);
    try {
      const updated = await api.updateDocumentClassification(doc.id, documentType);
      await loadDocuments();
      if (selected?.id === doc.id) await openDetail(updated);
      setNotice("Classification mise à jour.");
    } catch (err) {
      setError(messageFor(err, "Classification impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onCancel(doc: DocumentItem) {
    if (!window.confirm(`Annuler le traitement de « ${doc.title} » ?`)) return;
    setBusyId(doc.id);
    setError(null);
    try {
      const updated = await api.cancelDocument(doc.id);
      await loadDocuments();
      if (selected?.id === doc.id) await openDetail(updated);
      setNotice("Traitement annulé.");
    } catch (err) {
      setError(messageFor(err, "Annulation impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onRetry(doc: DocumentItem) {
    setBusyId(doc.id);
    setError(null);
    try {
      const updated = await api.retryDocument(doc.id);
      await loadDocuments();
      if (selected?.id === doc.id) await openDetail(updated);
      setNotice("Traitement relancé.");
    } catch (err) {
      setError(messageFor(err, "Relance impossible."));
    } finally {
      setBusyId(null);
    }
  }

  async function onDownload(doc: DocumentItem) {
    setBusyId(doc.id);
    try {
      const blob = await downloadDocumentBlob(doc.id);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = doc.source_filename;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(messageFor(err, "Téléchargement impossible."));
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Documents</h1>
          <p className="mt-1 text-sm text-muted">
            Import, extraction et indexation avec provenance vérifiable.
          </p>
        </div>
        <Badge variant="neutral">{total} document{total > 1 ? "s" : ""}</Badge>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="success">{notice}</Alert> : null}

      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Recherche sémantique</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <form className="flex gap-2" onSubmit={onSearch}>
                <div className="relative flex-1">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
                  <Input
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Rechercher dans le contenu des documents…"
                    className="pl-9"
                    aria-label="Recherche dans le contenu"
                  />
                </div>
                <Button type="submit" disabled={searching}>
                  {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : "Rechercher"}
                </Button>
              </form>

              {searchResults ? (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="text-xs text-muted">
                      {searchResults.results.length} résultat(s) — mode{" "}
                      {searchResults.mode === "vector" ? "vectoriel" : "lexical"}
                    </p>
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setSearchResults(null)}
                    >
                      <X className="h-3.5 w-3.5" /> Effacer
                    </Button>
                  </div>
                  {searchResults.results.length === 0 ? (
                    <p className="rounded-lg border border-border p-3 text-sm text-muted">
                      Aucun passage ne correspond. Essayez d&apos;autres termes ou vérifiez que
                      vos documents sont au statut « Prêt ».
                    </p>
                  ) : (
                    searchResults.results.map((result) => (
                      <button
                        key={result.chunk_id}
                        onClick={() => {
                          void (async () => {
                            const doc =
                              documents?.find((d) => d.id === result.document_id) ??
                              (await api.getDocument(result.document_id));
                            await openDetail(doc);
                          })();
                        }}
                        className="block w-full rounded-lg border border-border p-3 text-left transition hover:border-blue/40 hover:bg-background"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-sm font-medium">{result.document_title}</span>
                          <Badge variant="blue">
                            {result.page_number
                              ? `p. ${result.page_number}`
                              : result.sheet_name
                                ? result.sheet_name
                                : result.locator ?? "extrait"}
                          </Badge>
                        </div>
                        <p className="mt-1 line-clamp-3 text-sm text-muted">{result.content}</p>
                      </button>
                    ))
                  )}
                </div>
              ) : null}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="gap-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <CardTitle>Bibliothèque</CardTitle>
                <div className="flex flex-wrap gap-2">
                  <select
                    aria-label="Filtrer par statut"
                    className="h-9 rounded-lg border border-border bg-surface px-2 text-sm"
                    value={statusFilter}
                    onChange={(e) => setStatusFilter(e.target.value)}
                  >
                    <option value="">Tous les statuts</option>
                    {Object.entries(statusLabels).map(([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Filtrer par dossier"
                    className="h-9 rounded-lg border border-border bg-surface px-2 text-sm"
                    value={collectionFilter}
                    onChange={(e) => setCollectionFilter(e.target.value)}
                  >
                    <option value="">Tous les dossiers</option>
                    {collections.map((collection) => (
                      <option key={collection.id} value={collection.id}>
                        {collection.name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
              <form
                className="flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault();
                  setAppliedTitle(titleSearch.trim());
                }}
              >
                <Input
                  value={titleSearch}
                  onChange={(e) => setTitleSearch(e.target.value)}
                  placeholder="Filtrer par titre ou nom de fichier"
                  aria-label="Filtrer par titre"
                />
                <Button type="submit" variant="secondary">
                  Filtrer
                </Button>
              </form>
            </CardHeader>
            <CardContent>
              {documents === null ? (
                <div className="space-y-2">
                  {[0, 1, 2].map((index) => (
                    <Skeleton key={index} className="h-14 w-full" />
                  ))}
                </div>
              ) : documents.length === 0 ? (
                <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-border px-6 py-12 text-center">
                  <FileText className="h-8 w-8 text-muted" />
                  <p className="font-medium">Aucun document</p>
                  <p className="max-w-sm text-sm text-muted">
                    {canWrite
                      ? "Importez un PDF, DOCX, XLSX ou CSV pour lancer l'extraction et l'indexation."
                      : "Aucun document n'est encore disponible dans cet espace."}
                  </p>
                </div>
              ) : (
                <ul className="divide-y divide-border">
                  {documents.map((doc) => (
                    <li
                      key={doc.id}
                      className={cn(
                        "flex flex-col gap-2 py-3 sm:flex-row sm:items-center sm:justify-between",
                        selected?.id === doc.id && "rounded-lg bg-background px-2",
                      )}
                    >
                      <button
                        className="min-w-0 flex-1 text-left"
                        onClick={() => void openDetail(doc)}
                      >
                        <div className="flex items-center gap-2">
                          <span className="truncate text-sm font-medium">{doc.title}</span>
                          <Badge variant={statusVariants[doc.status] ?? "neutral"}>
                            {statusLabels[doc.status] ?? doc.status}
                          </Badge>
                        </div>
                        <p className="mt-0.5 truncate text-xs text-muted">
                          {doc.source_filename} · {formatBytes(doc.size_bytes)} ·{" "}
                          {doc.chunk_count} segment(s) · {formatDate(doc.created_at)}
                        </p>
                        {doc.status === "failed" && doc.error_message ? (
                          <p className="mt-1 truncate text-xs text-danger">{doc.error_message}</p>
                        ) : null}
                      </button>
                      <div className="flex shrink-0 items-center gap-1">
                        <Button
                          variant="ghost"
                          size="icon"
                          title="Télécharger"
                          disabled={busyId === doc.id}
                          onClick={() => void onDownload(doc)}
                        >
                          <Download className="h-4 w-4" />
                        </Button>
                        {canWrite ? (
                          <>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Réindexer"
                              disabled={busyId === doc.id}
                              onClick={() => void onReindex(doc)}
                            >
                              <RefreshCw
                                className={cn("h-4 w-4", busyId === doc.id && "animate-spin")}
                              />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              title="Supprimer"
                              disabled={busyId === doc.id}
                              onClick={() => void onDelete(doc)}
                            >
                              <Trash2 className="h-4 w-4 text-danger" />
                            </Button>
                          </>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          {selected ? (
            <Card>
              <CardHeader className="flex-row items-start justify-between">
                <div>
                  <CardTitle>{selected.title}</CardTitle>
                  <p className="mt-1 text-xs text-muted">
                    {selected.source_filename} · {selected.mime_type} ·{" "}
                    {formatBytes(selected.size_bytes)}
                  </p>
                </div>
                <Button variant="ghost" size="icon" onClick={() => setSelected(null)} title="Fermer">
                  <X className="h-4 w-4" />
                </Button>
              </CardHeader>
              <CardContent className="space-y-5">
                <div className="flex flex-wrap gap-2">
                  <Badge variant={statusVariants[selected.status] ?? "neutral"}>
                    {statusLabels[selected.status] ?? selected.status}
                  </Badge>
                  <Badge variant="neutral">Embeddings : {selected.embedding_status}</Badge>
                  <Badge variant="neutral">{selected.chunk_count} segments</Badge>
                  <Badge variant="blue">
                    {documentTypeLabels[selected.document_type] ?? selected.document_type} ·{" "}
                    {Math.round(selected.classification_confidence * 100)} %
                  </Badge>
                  {canWrite ? (
                    <>
                      {["received", "validating", "processing", "indexing"].includes(
                        selected.status,
                      ) ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => void onCancel(selected)}
                          disabled={busyId === selected.id}
                        >
                          Annuler
                        </Button>
                      ) : null}
                      {["failed", "cancelled"].includes(selected.status) ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => void onRetry(selected)}
                          disabled={busyId === selected.id}
                        >
                          <RefreshCw className="h-3.5 w-3.5" />
                          Relancer
                        </Button>
                      ) : null}
                      <input
                        ref={versionInputRef}
                        type="file"
                        accept=".pdf,.docx,.xlsx,.csv"
                        className="hidden"
                        onChange={(e) => void onVersionSelected(e)}
                      />
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => versionInputRef.current?.click()}
                        disabled={busyId === selected.id}
                      >
                        <FileUp className="h-3.5 w-3.5" />
                        Nouvelle version
                      </Button>
                    </>
                  ) : null}
                </div>

                {selected.error_message ? (
                  <Alert variant="warning">{selected.error_message}</Alert>
                ) : null}

                {canWrite ? (
                  <div className="flex flex-wrap items-center gap-2">
                    <Label htmlFor="document-type" className="text-sm">
                      Type de document
                    </Label>
                    <select
                      id="document-type"
                      className="h-9 rounded-lg border border-border bg-surface px-2 text-sm"
                      value={selected.document_type}
                      onChange={(e) =>
                        void onClassify(selected, e.target.value)
                      }
                      disabled={busyId === selected.id}
                    >
                      {Object.entries(documentTypeLabels).map(([value, label]) => (
                        <option key={value} value={value}>
                          {label}
                        </option>
                      ))}
                    </select>
                  </div>
                ) : null}

                <div>
                  <p className="mb-2 text-sm font-medium">Versions</p>
                  {detailLoading ? (
                    <Skeleton className="h-10 w-full" />
                  ) : versions && versions.length > 0 ? (
                    <ul className="space-y-1 text-sm">
                      {versions.map((version) => (
                        <li
                          key={version.id}
                          className="flex items-center justify-between rounded-md border border-border px-3 py-2"
                        >
                          <span>v{version.version_number}</span>
                          <span className="text-xs text-muted">
                            {formatBytes(version.size_bytes)} · {formatDate(version.created_at)} ·{" "}
                            {statusLabels[version.status] ?? version.status}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-sm text-muted">Aucune version.</p>
                  )}
                </div>

                <div>
                  <p className="mb-2 text-sm font-medium">Extraits indexés</p>
                  {detailLoading ? (
                    <div className="space-y-2">
                      <Skeleton className="h-16 w-full" />
                      <Skeleton className="h-16 w-full" />
                    </div>
                  ) : chunks && chunks.length > 0 ? (
                    <ul className="space-y-2">
                      {chunks.map((chunk) => (
                        <li key={chunk.id} className="rounded-lg border border-border p-3">
                          <div className="mb-1 flex items-center gap-2">
                            <Badge variant="blue">
                              {chunk.page_number
                                ? `page ${chunk.page_number}`
                                : chunk.sheet_name
                                  ? chunk.sheet_name
                                  : chunk.locator ?? `#${chunk.chunk_index}`}
                            </Badge>
                            <span className="text-xs text-muted">
                              {chunk.token_count ?? "?"} tokens
                            </span>
                          </div>
                          <p className="line-clamp-4 text-sm text-muted">{chunk.content}</p>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-sm text-muted">
                      Aucun extrait disponible pour ce document.
                    </p>
                  )}
                </div>
              </CardContent>
            </Card>
          ) : null}
        </div>

        <div className="space-y-6">
          {canWrite ? (
            <Card>
              <CardHeader>
                <CardTitle>Importer</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="space-y-1.5">
                  <Label htmlFor="upload-title">Titre (optionnel)</Label>
                  <Input
                    id="upload-title"
                    value={uploadTitle}
                    onChange={(e) => setUploadTitle(e.target.value)}
                    placeholder="Nom lisible du document"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="upload-collection">Dossier</Label>
                  <select
                    id="upload-collection"
                    className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                    value={uploadCollection}
                    onChange={(e) => setUploadCollection(e.target.value)}
                  >
                    <option value="">Sans dossier</option>
                    {collections.map((collection) => (
                      <option key={collection.id} value={collection.id}>
                        {collection.name}
                      </option>
                    ))}
                  </select>
                </div>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.xlsx,.csv"
                  className="hidden"
                  onChange={(e) => void onFileSelected(e)}
                />
                <Button
                  className="w-full"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploading}
                >
                  {uploading ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <FileUp className="h-4 w-4" />
                  )}
                  {uploading ? "Traitement…" : "Choisir un fichier"}
                </Button>
                <p className="text-xs text-muted">
                  Formats : PDF, DOCX, XLSX, CSV. Taille maximale configurée côté serveur.
                </p>
              </CardContent>
            </Card>
          ) : (
            <Alert variant="info" title="Lecture seule">
              Votre rôle vous permet de consulter et rechercher les documents, mais pas de les
              importer ou les modifier.
            </Alert>
          )}

          {canWrite ? (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FolderPlus className="h-4 w-4" /> Dossiers
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                {collections.length === 0 ? (
                  <p className="text-sm text-muted">Aucun dossier pour le moment.</p>
                ) : (
                  <ul className="space-y-1 text-sm">
                    {collections.map((collection) => (
                      <li key={collection.id} className="flex justify-between gap-2">
                        <span className="truncate">{collection.name}</span>
                        <span className="text-xs text-muted">
                          {collection.description ?? ""}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
                <form className="flex gap-2" onSubmit={onCreateCollection}>
                  <Input
                    value={newCollectionName}
                    onChange={(e) => setNewCollectionName(e.target.value)}
                    placeholder="Nouveau dossier"
                    aria-label="Nom du nouveau dossier"
                  />
                  <Button type="submit" variant="secondary" disabled={creatingCollection}>
                    {creatingCollection ? <Loader2 className="h-4 w-4 animate-spin" /> : "Créer"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>
    </div>
  );
}
