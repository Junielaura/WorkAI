"use client";

import {
  Archive,
  Bell,
  CalendarClock,
  CheckCircle2,
  Download,
  FileBarChart,
  Loader2,
  Play,
  Plus,
  RefreshCw,
  Send,
  Trash2,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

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
  downloadLatestReportBlob,
  downloadReportRunBlob,
  type ReportExportFormat,
  type DashboardSummary,
  type DocumentItem,
  type NotificationItem,
  type ReportCheckSummary,
  type ReportDetail,
  type ReportFrequency,
  type ReportRun,
  type ReportRunSummary,
  type ReportSummary,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { cn } from "@/lib/utils";

const selectClass =
  "rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";
const textareaClass =
  "w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";

const frequencies: { value: ReportFrequency; label: string }[] = [
  { value: "daily", label: "Quotidien" },
  { value: "weekly", label: "Hebdomadaire" },
  { value: "monthly", label: "Mensuel" },
];

const timezones = [
  "Europe/Paris",
  "Europe/London",
  "Europe/Brussels",
  "Europe/Zurich",
  "Africa/Casablanca",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Asia/Tokyo",
  "UTC",
];

const statusLabels: Record<string, string> = {
  draft: "Brouillon",
  generating: "Génération",
  review: "En revue",
  approved: "Approuvé",
  published: "Publié",
  rejected: "Rejeté",
  failed: "Échec",
  archived: "Archivé",
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

function statusBadge(status: string) {
  if (status === "published") return <Badge variant="success">{statusLabels[status]}</Badge>;
  if (status === "approved") return <Badge variant="teal">{statusLabels[status]}</Badge>;
  if (status === "review") return <Badge variant="blue">{statusLabels[status]}</Badge>;
  if (status === "rejected" || status === "failed") {
    return <Badge variant="danger">{statusLabels[status]}</Badge>;
  }
  if (status === "archived") return <Badge variant="neutral">{statusLabels[status]}</Badge>;
  if (status === "generating") return <Badge variant="warning">{statusLabels[status]}</Badge>;
  return <Badge variant="neutral">{statusLabels[status] ?? status}</Badge>;
}

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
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

function checksFor(run: ReportRun): Partial<ReportCheckSummary> {
  return run.checks ?? run.content?.checks ?? {};
}

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportSummary[] | null>(null);
  const [detail, setDetail] = useState<ReportDetail | null>(null);
  const [activeRun, setActiveRun] = useState<ReportRun | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [dashboards, setDashboards] = useState<DashboardSummary[]>([]);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [frequency, setFrequency] = useState<ReportFrequency>("monthly");
  const [timezone, setTimezone] = useState("Europe/Paris");
  const [selectedDocuments, setSelectedDocuments] = useState<string[]>([]);
  const [selectedDashboard, setSelectedDashboard] = useState("");
  const [comparePrevious, setComparePrevious] = useState(true);
  const [scheduleEnabled, setScheduleEnabled] = useState(true);

  const [periodStart, setPeriodStart] = useState("");
  const [periodEnd, setPeriodEnd] = useState("");
  const [comment, setComment] = useState("");

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const role = getSession()?.role ?? "";
  const canWrite = ["owner", "admin", "collaborator"].includes(role);
  const canValidate = ["owner", "admin", "validator"].includes(role);

  const unreadCount = useMemo(
    () => notifications.filter((item) => item.read_at === null).length,
    [notifications],
  );

  const loadNotifications = useCallback(async () => {
    try {
      const items = await api.listNotifications({ limit: 20 });
      setNotifications(items);
    } catch {
      setNotifications([]);
    }
  }, []);

  const loadReports = useCallback(async () => {
    try {
      const items = await api.listReports();
      setReports(items);
      return items;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les rapports."));
      setReports([]);
      return [];
    }
  }, []);

  const openReport = useCallback(async (reportId: string) => {
    try {
      const loaded = await api.getReport(reportId);
      setDetail(loaded);
      setActiveRun(null);
      setPeriodStart("");
      setPeriodEnd("");
      setComment("");
      const latest = loaded.latest_run;
      if (latest) {
        try {
          setActiveRun(await api.getReportRun(loaded.id, latest.id));
        } catch {
          setActiveRun(null);
        }
      }
    } catch (err) {
      setError(messageFor(err, "Impossible de charger le rapport."));
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .listDocuments({ status: "ready", limit: 100 })
      .then((result) => {
        if (active) setDocuments(result.items);
      })
      .catch(() => undefined);
    api
      .listDashboards()
      .then((items) => {
        if (active) setDashboards(items);
      })
      .catch(() => undefined);
    void loadNotifications();
    void loadReports().then((items) => {
      if (active && items.length > 0) void openReport(items[0].id);
    });
    return () => {
      active = false;
    };
  }, [loadNotifications, loadReports, openReport]);

  async function refreshReport(reportId: string) {
    const loaded = await api.getReport(reportId);
    setDetail(loaded);
    const items = await api.listReports();
    setReports(items);
    return loaded;
  }

  async function createReport(event: React.FormEvent) {
    event.preventDefault();
    const cleanTitle = title.trim();
    if (!cleanTitle || busy) return;
    if (selectedDocuments.length === 0 && !selectedDashboard) {
      setError("Sélectionnez au moins un document ou un dashboard.");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.createReport({
        title: cleanTitle,
        description: description.trim() || null,
        frequency,
        timezone,
        document_ids: selectedDocuments,
        dashboard_id: selectedDashboard || null,
        compare_previous: comparePrevious,
        schedule_enabled: scheduleEnabled,
      });
      setTitle("");
      setDescription("");
      setSelectedDocuments([]);
      setSelectedDashboard("");
      const items = await loadReports();
      await openReport(created.id);
      if (items.length > 0) setDetail((current) => current ?? created);
      setNotice("Rapport périodique créé.");
    } catch (err) {
      setError(messageFor(err, "La création du rapport a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function triggerRun(reportId: string, period?: { period_start: string; period_end: string }) {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const run = await api.runReport(reportId, period);
      setActiveRun(run);
      setComment("");
      await refreshReport(reportId);
      await loadNotifications();
      setNotice(
        run.status === "failed"
          ? "La génération a échoué. Consultez les alertes."
          : "Rapport généré et soumis à validation.",
      );
    } catch (err) {
      setError(messageFor(err, "L'exécution du rapport a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function runNow() {
    if (!detail) return;
    if ((periodStart && !periodEnd) || (!periodStart && periodEnd)) {
      setError("Indiquez une date de début et une date de fin.");
      return;
    }
    await triggerRun(
      detail.id,
      periodStart && periodEnd
        ? { period_start: periodStart, period_end: periodEnd }
        : undefined,
    );
  }

  async function lifecycle(action: "approve" | "reject" | "publish" | "archive") {
    if (!detail || !activeRun || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      let updated: ReportRun;
      if (action === "approve") {
        updated = await api.approveReportRun(detail.id, activeRun.id, comment.trim() || undefined);
      } else if (action === "reject") {
        updated = await api.rejectReportRun(detail.id, activeRun.id, comment.trim() || undefined);
      } else if (action === "publish") {
        updated = await api.publishReportRun(detail.id, activeRun.id);
      } else {
        updated = await api.archiveReportRun(detail.id, activeRun.id);
      }
      setActiveRun(updated);
      setComment("");
      await refreshReport(detail.id);
      await loadNotifications();
      setNotice("Statut du rapport mis à jour.");
    } catch (err) {
      setError(messageFor(err, "La mise à jour du statut a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleSchedule() {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.updateReport(detail.id, {
        schedule_enabled: !detail.schedule_enabled,
      });
      setDetail(updated);
      await loadReports();
      setNotice(updated.schedule_enabled ? "Planification activée." : "Planification suspendue.");
    } catch (err) {
      setError(messageFor(err, "La mise à jour de la planification a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function removeReport() {
    if (!detail || busy) return;
    if (!window.confirm("Supprimer ce rapport et tout son historique ?")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteReport(detail.id);
      setDetail(null);
      setActiveRun(null);
      const items = await loadReports();
      if (items.length > 0) await openReport(items[0].id);
    } catch (err) {
      setError(messageFor(err, "La suppression du rapport a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function exportLatest(format: ReportExportFormat) {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadLatestReportBlob(detail.id, format);
      saveBlob(blob, `rapport-${detail.title}.${format}`);
    } catch (err) {
      setError(messageFor(err, "L'export a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function exportRun(format: ReportExportFormat) {
    if (!detail || !activeRun || busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadReportRunBlob(detail.id, activeRun.id, format);
      saveBlob(blob, `rapport-${activeRun.run_number}.${format}`);
    } catch (err) {
      setError(messageFor(err, "L'export a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function markRead(notificationId: string) {
    try {
      await api.markNotificationRead(notificationId);
      await loadNotifications();
    } catch {
      // silencieux : la notification reste disponible
    }
  }

  async function markAllRead() {
    try {
      await api.readAllNotifications();
      await loadNotifications();
    } catch {
      // silencieux
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Rapports périodiques</h1>
          <p className="mt-1 text-sm text-muted">
            Collecte déterministe des sources, contrôles de complétude et de fraîcheur,
            comparaison avec la période précédente, validation humaine puis publication explicite.
          </p>
        </div>
        {detail ? (
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void exportLatest("json")}
              disabled={busy || !detail.latest_run}
            >
              <Download className="h-4 w-4" /> Export JSON
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void exportLatest("csv")}
              disabled={busy || !detail.latest_run}
            >
              <Download className="h-4 w-4" /> CSV
            </Button>
            {(["docx", "pdf", "xlsx"] as const).map((format) => (
              <Button
                key={format}
                size="sm"
                variant="secondary"
                onClick={() => void exportLatest(format)}
                disabled={busy || !detail.latest_run}
              >
                <Download className="h-4 w-4" /> {format.toUpperCase()}
              </Button>
            ))}
          </div>
        ) : null}
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <FileBarChart className="h-4 w-4 text-blue" />
              Nouveau rapport périodique
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createReport} className="space-y-3">
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                <Input
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder="Titre du rapport"
                  aria-label="Titre du rapport"
                />
                <select
                  className={selectClass}
                  value={frequency}
                  onChange={(event) => setFrequency(event.target.value as ReportFrequency)}
                  aria-label="Fréquence"
                >
                  {frequencies.map((item) => (
                    <option key={item.value} value={item.value}>
                      {item.label}
                    </option>
                  ))}
                </select>
                <select
                  className={selectClass}
                  value={timezone}
                  onChange={(event) => setTimezone(event.target.value)}
                  aria-label="Fuseau horaire"
                >
                  {timezones.map((zone) => (
                    <option key={zone} value={zone}>
                      {zone}
                    </option>
                  ))}
                </select>
                <select
                  className={selectClass}
                  value={selectedDashboard}
                  onChange={(event) => setSelectedDashboard(event.target.value)}
                  aria-label="Dashboard source"
                >
                  <option value="">Aucun dashboard</option>
                  {dashboards.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.title} ({item.kpi_count} KPI)
                    </option>
                  ))}
                </select>
              </div>
              <Input
                value={description}
                onChange={(event) => setDescription(event.target.value)}
                placeholder="Description (facultatif)"
                aria-label="Description du rapport"
              />
              <div>
                <label className="mb-1 block text-xs font-medium text-muted">
                  Documents sources (Ctrl/Cmd pour sélection multiple)
                </label>
                <select
                  multiple
                  className={cn(selectClass, "h-28 w-full")}
                  value={selectedDocuments}
                  onChange={(event) =>
                    setSelectedDocuments(
                      Array.from(event.target.selectedOptions, (option) => option.value),
                    )
                  }
                  aria-label="Documents sources"
                >
                  {documents.map((document) => (
                    <option key={document.id} value={document.id}>
                      {document.title} ({document.extension})
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={comparePrevious}
                    onChange={(event) => setComparePrevious(event.target.checked)}
                  />
                  Comparer avec la période précédente
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    checked={scheduleEnabled}
                    onChange={(event) => setScheduleEnabled(event.target.checked)}
                  />
                  Planification active
                </label>
                <Button type="submit" disabled={busy || !title.trim()}>
                  {busy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )}
                  Créer le rapport
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : (
        <Alert variant="info">
          Votre rôle permet de consulter les rapports, mais pas d'en créer.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <div className="space-y-4">
          <Card className="h-fit">
            <CardHeader>
              <CardTitle className="text-base">Rapports</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-2">
              {reports === null ? (
                <div className="space-y-2 p-2">
                  <Skeleton className="h-14 w-full" />
                  <Skeleton className="h-14 w-full" />
                </div>
              ) : reports.length === 0 ? (
                <p className="p-3 text-sm text-muted">Aucun rapport pour le moment.</p>
              ) : (
                reports.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => void openReport(item.id)}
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
                      {frequencies.find((entry) => entry.value === item.frequency)?.label ??
                        item.frequency}{" "}
                      · {item.timezone}
                    </p>
                    <p className="text-xs text-muted">
                      Prochaine : {formatDateTime(item.next_run_at)}
                    </p>
                  </button>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2 text-base">
                <Bell className="h-4 w-4 text-warning" />
                Notifications
                {unreadCount > 0 ? <Badge variant="warning">{unreadCount}</Badge> : null}
              </CardTitle>
              {unreadCount > 0 ? (
                <Button size="sm" variant="ghost" onClick={() => void markAllRead()}>
                  Tout lire
                </Button>
              ) : null}
            </CardHeader>
            <CardContent className="space-y-2">
              {notifications.length === 0 ? (
                <p className="text-sm text-muted">Aucune notification.</p>
              ) : (
                notifications.slice(0, 6).map((item) => (
                  <div
                    key={item.id}
                    className={cn(
                      "rounded-md border border-border/70 p-2 text-xs",
                      item.read_at === null && "bg-warning/5",
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <p className="font-medium">{item.title}</p>
                      {item.read_at === null ? (
                        <button
                          type="button"
                          className="text-[11px] text-muted underline"
                          onClick={() => void markRead(item.id)}
                        >
                          Lu
                        </button>
                      ) : null}
                    </div>
                    <p className="mt-1 text-muted">{item.body}</p>
                    <p className="mt-1 text-[11px] text-muted">{formatDateTime(item.created_at)}</p>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-4">
          {!detail ? (
            <Card className="min-h-[320px]">
              <CardContent className="grid h-full place-items-center py-16 text-center text-sm text-muted">
                Sélectionnez un rapport ou créez-en un nouveau.
              </CardContent>
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader className="border-b border-border/70">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <CardTitle>{detail.title}</CardTitle>
                        {statusBadge(detail.status)}
                      </div>
                      {detail.description ? (
                        <p className="mt-1 text-sm text-muted">{detail.description}</p>
                      ) : null}
                      <p className="mt-2 text-xs text-muted">
                        {frequencies.find((entry) => entry.value === detail.frequency)?.label ??
                          detail.frequency}{" "}
                        · {detail.timezone} ·{" "}
                        {detail.schedule_enabled ? "planifié" : "suspendu"} · prochaine
                        exécution {formatDateTime(detail.next_run_at)}
                      </p>
                    </div>
                    {canWrite ? (
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" variant="secondary" onClick={() => void toggleSchedule()} disabled={busy}>
                          <CalendarClock className="h-4 w-4" />
                          {detail.schedule_enabled ? "Suspendre" : "Planifier"}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => void removeReport()} disabled={busy}>
                          <Trash2 className="h-4 w-4" /> Supprimer
                        </Button>
                      </div>
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 py-4">
                  <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                    <Input
                      type="date"
                      value={periodStart}
                      onChange={(event) => setPeriodStart(event.target.value)}
                      aria-label="Début de période"
                    />
                    <Input
                      type="date"
                      value={periodEnd}
                      onChange={(event) => setPeriodEnd(event.target.value)}
                      aria-label="Fin de période"
                    />
                    <Button onClick={() => void runNow()} disabled={busy || !canWrite}>
                      {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
                      Exécuter
                    </Button>
                  </div>
                  <p className="text-xs text-muted">
                    Sans dates, la période précédente est calculée automatiquement selon la
                    fréquence et le fuseau horaire. Les doublons de période sont bloqués.
                  </p>
                </CardContent>
              </Card>

              <RunsHistory
                runs={detail.runs}
                activeRunId={activeRun?.id ?? null}
                onSelect={async (run) => {
                  setActiveRun(null);
                  setComment("");
                  try {
                    setActiveRun(await api.getReportRun(detail.id, run.id));
                  } catch (err) {
                    setError(messageFor(err, "Impossible de charger l'exécution."));
                  }
                }}
              />

              {activeRun ? (
                <RunDetail
                  run={activeRun}
                  canWrite={canWrite}
                  canValidate={canValidate}
                  busy={busy}
                  comment={comment}
                  onCommentChange={setComment}
                  onLifecycle={lifecycle}
                  onRetry={() =>
                    void triggerRun(detail.id, {
                      period_start: activeRun.period_start,
                      period_end: activeRun.period_end,
                    })
                  }
                  onExport={exportRun}
                />
              ) : (
                <Card>
                  <CardContent className="py-8 text-center text-sm text-muted">
                    Aucune exécution sélectionnée. Lancez le rapport pour créer une version.
                  </CardContent>
                </Card>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function RunsHistory({
  runs,
  activeRunId,
  onSelect,
}: {
  runs: ReportRunSummary[];
  activeRunId: string | null;
  onSelect: (run: ReportRunSummary) => void;
}) {
  return (
    <Card>
      <CardHeader className="border-b border-border/70">
        <CardTitle className="text-base">Historique des exécutions</CardTitle>
      </CardHeader>
      <CardContent className="py-3">
        {runs.length === 0 ? (
          <p className="text-sm text-muted">Aucune exécution.</p>
        ) : (
          <div className="space-y-1">
            {runs.map((run) => (
              <button
                key={run.id}
                type="button"
                onClick={() => onSelect(run)}
                className={cn(
                  "flex w-full flex-wrap items-center justify-between gap-2 rounded-md px-2 py-2 text-left text-sm",
                  activeRunId === run.id ? "bg-primary/10" : "hover:bg-background/60",
                )}
              >
                <span className="font-medium">#{run.run_number}</span>
                <span className="text-muted">
                  {run.period_start} → {run.period_end}
                </span>
                {statusBadge(run.status)}
                <span className="text-xs text-muted">{formatDateTime(run.generated_at)}</span>
                <span className="text-xs text-muted">
                  {run.checks?.complete ? "complète" : "incomplète"} ·{" "}
                  {run.checks?.fresh ? "fraîche" : "à rafraîchir"}
                </span>
              </button>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function RunDetail({
  run,
  canWrite,
  canValidate,
  busy,
  comment,
  onCommentChange,
  onLifecycle,
  onRetry,
  onExport,
}: {
  run: ReportRun;
  canWrite: boolean;
  canValidate: boolean;
  busy: boolean;
  comment: string;
  onCommentChange: (value: string) => void;
  onLifecycle: (action: "approve" | "reject" | "publish" | "archive") => void;
  onRetry: () => void;
  onExport: (format: ReportExportFormat) => void;
}) {
  const checks = checksFor(run);
  const content = run.content ?? {};
  const sources = content.sources ?? [];
  const kpis = content.kpis ?? [];
  const highlights = content.highlights ?? [];
  const warnings = content.warnings ?? checks.warnings ?? [];

  return (
    <Card>
      <CardHeader className="border-b border-border/70">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <CardTitle>Exécution #{run.run_number}</CardTitle>
              {statusBadge(run.status)}
              {run.attempt > 1 ? <Badge variant="neutral">tentative {run.attempt}</Badge> : null}
            </div>
            <p className="mt-1 text-xs text-muted">
              {run.period_start} → {run.period_end} · généré {formatDateTime(run.generated_at)} ·{" "}
              {run.generator}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={() => onExport("json")} disabled={busy}>
              <Download className="h-4 w-4" /> JSON
            </Button>
            <Button size="sm" variant="secondary" onClick={() => onExport("csv")} disabled={busy}>
              <Download className="h-4 w-4" /> CSV
            </Button>
            {(["docx", "pdf", "xlsx"] as const).map((format) => (
              <Button
                key={format}
                size="sm"
                variant="secondary"
                onClick={() => onExport(format)}
                disabled={busy}
              >
                <Download className="h-4 w-4" /> {format.toUpperCase()}
              </Button>
            ))}
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4 py-4">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant={checks.complete ? "success" : "danger"}>
            <CheckCircle2 className="h-3 w-3" />
            Complétude {checks.complete ? "OK" : "incomplète"}
          </Badge>
          <Badge variant={checks.fresh ? "success" : "warning"}>
            <RefreshCw className="h-3 w-3" />
            Fraîcheur {checks.fresh ? "OK" : "à vérifier"}
          </Badge>
          <Badge variant="neutral">
            {checks.source_available ?? 0}/{checks.source_total ?? 0} sources
          </Badge>
          {content.dashboard ? (
            <Badge variant="blue">Dashboard : {content.dashboard.title}</Badge>
          ) : null}
          {content.previous_run ? (
            <Badge variant="neutral">
              Comparé à {content.previous_run.period_start} → {content.previous_run.period_end}
            </Badge>
          ) : null}
        </div>

        {run.status === "failed" ? (
          <Alert variant="danger" title="Échec de génération">
            {run.error_message ?? "La génération a échoué."}
            {canWrite ? (
              <div className="mt-2">
                <Button size="sm" variant="secondary" onClick={onRetry} disabled={busy}>
                  <RefreshCw className="h-4 w-4" /> Relancer
                </Button>
              </div>
            ) : null}
          </Alert>
        ) : null}

        {warnings.length > 0 ? (
          <Alert variant="warning" title="Contrôles qualité">
            <ul className="list-disc space-y-1 pl-4">
              {warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          </Alert>
        ) : null}

        {highlights.length > 0 ? (
          <div>
            <h4 className="text-sm font-medium">Synthèse</h4>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
              {highlights.map((highlight) => (
                <li key={highlight}>{highlight}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {sources.length > 0 ? (
          <div>
            <h4 className="text-sm font-medium">Sources documentaires</h4>
            <div className="mt-2 overflow-x-auto rounded-md border border-border/70">
              <table className="w-full text-left text-xs">
                <thead className="bg-background/60 text-muted">
                  <tr>
                    <th className="px-3 py-2 font-medium">Document</th>
                    <th className="px-3 py-2 font-medium">Version</th>
                    <th className="px-3 py-2 font-medium">Statut</th>
                    <th className="px-3 py-2 font-medium">Traité le</th>
                    <th className="px-3 py-2 font-medium">Fraîcheur</th>
                  </tr>
                </thead>
                <tbody>
                  {sources.map((source) => (
                    <tr key={`${source.document_id}-${source.version_number}`} className="border-t border-border/60">
                      <td className="px-3 py-2">{source.title}</td>
                      <td className="px-3 py-2">v{source.version_number}</td>
                      <td className="px-3 py-2">{source.status}</td>
                      <td className="px-3 py-2">{formatDateTime(source.processed_at)}</td>
                      <td className="px-3 py-2">
                        {source.fresh ? (
                          <Badge variant="success">À jour</Badge>
                        ) : (
                          <Badge variant="warning">{source.age_days ?? "?"} j</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        ) : null}

        {kpis.length > 0 ? (
          <div>
            <h4 className="text-sm font-medium">Indicateurs KPI</h4>
            <div className="mt-2 grid gap-3 sm:grid-cols-2">
              {kpis.map((kpi) => (
                <div key={kpi.id} className="rounded-lg border border-border/70 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-sm font-medium">{kpi.name}</p>
                    {statusBadge(kpi.status === "fresh" ? "approved" : "review")}
                  </div>
                  <p className="mt-1 text-xl font-semibold">
                    {formatNumber(kpi.value)} <span className="text-xs text-muted">{kpi.unit}</span>
                  </p>
                  <p className="mt-1 text-xs text-muted">{kpi.formula}</p>
                  <p className="mt-1 text-xs text-muted">
                    {kpi.period} · source {kpi.source_document_title}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2 text-xs">
                    {kpi.delta_pct !== null ? (
                      <Badge variant={kpi.delta_pct >= 0 ? "success" : "danger"}>
                        {kpi.delta_pct >= 0 ? "+" : ""}
                        {formatNumber(kpi.delta_pct)} % vs période
                      </Badge>
                    ) : null}
                    {kpi.previous_report_value !== null ? (
                      <Badge variant="neutral">
                        précédent {formatNumber(kpi.previous_report_value)} · Δ{" "}
                        {formatNumber(kpi.report_delta)}
                      </Badge>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ) : null}

        <div className="space-y-2 border-t border-border/70 pt-3">
          <label className="block text-xs font-medium text-muted">
            Commentaire de validation (facultatif)
          </label>
          <textarea
            className={textareaClass}
            rows={2}
            value={comment}
            onChange={(event) => onCommentChange(event.target.value)}
            placeholder="Précisez une correction ou une décision…"
          />
          <div className="flex flex-wrap gap-2">
            {run.status === "review" && canValidate ? (
              <>
                <Button variant="primary" size="sm" onClick={() => onLifecycle("approve")} disabled={busy}>
                  <CheckCircle2 className="h-4 w-4" /> Approuver
                </Button>
                <Button variant="danger" size="sm" onClick={() => onLifecycle("reject")} disabled={busy}>
                  <XCircle className="h-4 w-4" /> Rejeter
                </Button>
              </>
            ) : null}
            {run.status === "approved" && canValidate ? (
              <Button variant="primary" size="sm" onClick={() => onLifecycle("publish")} disabled={busy}>
                <Send className="h-4 w-4" /> Publier
              </Button>
            ) : null}
            {["published", "rejected"].includes(run.status) && canValidate ? (
              <Button variant="secondary" size="sm" onClick={() => onLifecycle("archive")} disabled={busy}>
                <Archive className="h-4 w-4" /> Archiver
              </Button>
            ) : null}
            {run.comment ? (
              <span className="self-center text-xs text-muted">Dernier commentaire : {run.comment}</span>
            ) : null}
          </div>
          {!canValidate && run.status === "review" ? (
            <p className="text-xs text-muted">
              La validation est réservée aux rôles validateur, administrateur ou propriétaire.
            </p>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}
