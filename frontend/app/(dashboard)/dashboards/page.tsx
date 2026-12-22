"use client";

import {
  BarChart3,
  Database,
  Download,
  FileSpreadsheet,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
} from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { KpiChart } from "@/components/kpi-chart";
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
  downloadDashboardExportBlob,
  downloadDatasetBlob,
  type DashboardDataset,
  type DashboardDetail,
  type DashboardKpi,
  type DashboardSummary,
  type DocumentItem,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { cn, formatDate } from "@/lib/utils";

const selectClass =
  "rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";
const textareaClass =
  "w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40";

const aggregations = [
  { value: "sum", label: "Somme" },
  { value: "avg", label: "Moyenne" },
  { value: "min", label: "Minimum" },
  { value: "max", label: "Maximum" },
  { value: "count", label: "Nombre de valeurs" },
  { value: "count_distinct", label: "Valeurs distinctes" },
];

const filters = [
  { value: "eq", label: "=" },
  { value: "neq", label: "≠" },
  { value: "gt", label: ">" },
  { value: "gte", label: "≥" },
  { value: "lt", label: "<" },
  { value: "lte", label: "≤" },
  { value: "contains", label: "contient" },
  { value: "in", label: "parmi" },
];

const granularities = [
  { value: "year", label: "Année (AAAA)" },
  { value: "quarter", label: "Trimestre (AAAA-Qn)" },
  { value: "month", label: "Mois (AAAA-MM)" },
];

const kindLabels: Record<string, string> = {
  numeric: "numérique",
  date: "date",
  text: "texte",
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

function formatNumber(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 }).format(value);
}

function freshnessBadge(status: string) {
  if (status === "fresh") return <Badge variant="success">À jour</Badge>;
  if (status === "stale") return <Badge variant="warning">À rafraîchir</Badge>;
  return <Badge variant="neutral">{status}</Badge>;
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

export default function DashboardsPage() {
  const [dashboards, setDashboards] = useState<DashboardSummary[] | null>(null);
  const [detail, setDetail] = useState<DashboardDetail | null>(null);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);

  const [dashboardTitle, setDashboardTitle] = useState("");
  const [dashboardDescription, setDashboardDescription] = useState("");
  const [datasetDocument, setDatasetDocument] = useState("");
  const [datasetSheet, setDatasetSheet] = useState("");

  const [kpiDatasetId, setKpiDatasetId] = useState("");
  const [kpiName, setKpiName] = useState("");
  const [kpiDefinition, setKpiDefinition] = useState("");
  const [kpiUnit, setKpiUnit] = useState("EUR");
  const [kpiPeriodLabel, setKpiPeriodLabel] = useState("");
  const [aggregation, setAggregation] = useState("sum");
  const [kpiColumn, setKpiColumn] = useState("");
  const [groupBy, setGroupBy] = useState("");
  const [filterColumn, setFilterColumn] = useState("");
  const [filterOperator, setFilterOperator] = useState("eq");
  const [filterValue, setFilterValue] = useState("");
  const [periodColumn, setPeriodColumn] = useState("");
  const [granularity, setGranularity] = useState("month");
  const [periodValue, setPeriodValue] = useState("");
  const [comparePrevious, setComparePrevious] = useState(false);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const role = getSession()?.role ?? "";
  const canWrite = ["owner", "admin", "collaborator"].includes(role);

  const tabularDocuments = useMemo(
    () => documents.filter((item) => [".csv", ".xlsx"].includes(item.extension)),
    [documents],
  );

  const activeDataset = useMemo(
    () => detail?.datasets.find((item) => item.id === kpiDatasetId) ?? null,
    [detail, kpiDatasetId],
  );

  const availableColumns = useMemo(() => {
    const columns = activeDataset?.columns ?? [];
    if (["sum", "avg", "min", "max"].includes(aggregation)) {
      return columns.filter((column) => column.kind === "numeric");
    }
    return columns;
  }, [activeDataset, aggregation]);

  const numericColumns = useMemo(
    () => (activeDataset?.columns ?? []).filter((column) => column.kind === "numeric"),
    [activeDataset],
  );
  const dateColumns = useMemo(
    () => (activeDataset?.columns ?? []).filter((column) => column.kind === "date"),
    [activeDataset],
  );

  const loadList = useCallback(async () => {
    try {
      const items = await api.listDashboards();
      setDashboards(items);
      return items;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les tableaux de bord."));
      setDashboards([]);
      return [];
    }
  }, []);

  const openDashboard = useCallback(async (dashboardId: string) => {
    try {
      const loaded = await api.getDashboard(dashboardId);
      setDetail(loaded);
      setKpiDatasetId(loaded.datasets[0]?.id ?? "");
    } catch (err) {
      setError(messageFor(err, "Impossible de charger le tableau de bord."));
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
    void loadList().then((items) => {
      if (active && items.length > 0) void openDashboard(items[0].id);
    });
    return () => {
      active = false;
    };
  }, [loadList, openDashboard]);

  function resetKpiForm() {
    setKpiName("");
    setKpiDefinition("");
    setKpiUnit("EUR");
    setKpiPeriodLabel("");
    setAggregation("sum");
    setKpiColumn("");
    setGroupBy("");
    setFilterColumn("");
    setFilterOperator("eq");
    setFilterValue("");
    setPeriodColumn("");
    setGranularity("month");
    setPeriodValue("");
    setComparePrevious(false);
  }

  async function refreshDetail(dashboardId: string) {
    const loaded = await api.getDashboard(dashboardId);
    setDetail(loaded);
    setDashboards((previous) =>
      previous
        ? previous.map((item) =>
            item.id === loaded.id
              ? {
                  ...item,
                  dataset_count: loaded.dataset_count,
                  kpi_count: loaded.kpi_count,
                  updated_at: loaded.updated_at,
                }
              : item,
          )
        : previous,
    );
  }

  async function createDashboard(event: React.FormEvent) {
    event.preventDefault();
    const title = dashboardTitle.trim();
    if (!title || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const created = await api.createDashboard(
        title,
        dashboardDescription.trim() || undefined,
      );
      setDashboardTitle("");
      setDashboardDescription("");
      await loadList();
      await openDashboard(created.id);
      setNotice("Tableau de bord créé.");
    } catch (err) {
      setError(messageFor(err, "La création du tableau de bord a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function addDataset(event: React.FormEvent) {
    event.preventDefault();
    if (!detail || !datasetDocument || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const dataset = await api.createDashboardDataset(
        detail.id,
        datasetDocument,
        datasetSheet.trim() || undefined,
      );
      setDatasetDocument("");
      setDatasetSheet("");
      await refreshDetail(detail.id);
      setKpiDatasetId(dataset.id);
      setNotice(`Jeu de données « ${dataset.document_title} » ajouté.`);
    } catch (err) {
      setError(messageFor(err, "L'ajout du jeu de données a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function createKpi(event: React.FormEvent) {
    event.preventDefault();
    if (!detail || !activeDataset || busy) return;
    const name = kpiName.trim();
    const definition = kpiDefinition.trim();
    if (!name || !definition || !kpiColumn) return;

    const specFilters =
      filterColumn && filterValue.trim()
        ? [
            {
              column: filterColumn,
              operator: filterOperator,
              value:
                filterOperator === "in"
                  ? filterValue
                      .split(",")
                      .map((item) => item.trim())
                      .filter(Boolean)
                  : filterValue.trim(),
            },
          ]
        : [];

    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await api.createDashboardKpi(detail.id, {
        dataset_id: activeDataset.id,
        name,
        definition,
        unit: kpiUnit.trim(),
        period_label: kpiPeriodLabel.trim() || null,
        spec: {
          aggregation,
          column: kpiColumn,
          filters: specFilters,
          period:
            periodColumn && periodValue.trim()
              ? {
                  column: periodColumn,
                  granularity,
                  value: periodValue.trim(),
                  compare_previous: comparePrevious,
                }
              : null,
          group_by: groupBy || null,
        },
      });
      await refreshDetail(detail.id);
      resetKpiForm();
      setNotice("KPI calculé et persisté de façon déterministe.");
    } catch (err) {
      setError(messageFor(err, "Le calcul du KPI a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function recomputeKpi(kpiId: string) {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      await api.computeDashboardKpi(detail.id, kpiId);
      await refreshDetail(detail.id);
      setNotice("KPI recalculé.");
    } catch (err) {
      setError(messageFor(err, "Le recalcul du KPI a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function removeKpi(kpiId: string) {
    if (!detail || busy) return;
    if (!window.confirm("Supprimer ce KPI ?")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteDashboardKpi(detail.id, kpiId);
      await refreshDetail(detail.id);
    } catch (err) {
      setError(messageFor(err, "La suppression du KPI a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function removeDataset(datasetId: string) {
    if (!detail || busy) return;
    if (!window.confirm("Supprimer ce jeu de données et ses KPI ?")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteDashboardDataset(detail.id, datasetId);
      await refreshDetail(detail.id);
      setKpiDatasetId("");
    } catch (err) {
      setError(messageFor(err, "La suppression du jeu de données a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function removeDashboard() {
    if (!detail || busy) return;
    if (!window.confirm("Supprimer ce tableau de bord et tout son contenu ?")) return;
    setBusy(true);
    setError(null);
    try {
      await api.deleteDashboard(detail.id);
      setDetail(null);
      const items = await loadList();
      if (items.length > 0) await openDashboard(items[0].id);
    } catch (err) {
      setError(messageFor(err, "La suppression du tableau de bord a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function exportDashboard(format: "json" | "csv") {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadDashboardExportBlob(detail.id, format);
      saveBlob(blob, `dashboard-kpi.${format}`);
    } catch (err) {
      setError(messageFor(err, "L'export a échoué."));
    } finally {
      setBusy(false);
    }
  }

  async function exportDataset(dataset: DashboardDataset) {
    if (!detail || busy) return;
    setBusy(true);
    setError(null);
    try {
      const blob = await downloadDatasetBlob(detail.id, dataset.id);
      saveBlob(blob, `${dataset.document_title}${dataset.extension}`);
    } catch (err) {
      setError(messageFor(err, "L'export du jeu de données a échoué."));
    } finally {
      setBusy(false);
    }
  }

  function changeAggregation(value: string) {
    setAggregation(value);
    setKpiColumn("");
  }

  function changeDataset(datasetId: string) {
    setKpiDatasetId(datasetId);
    setKpiColumn("");
    setGroupBy("");
    setFilterColumn("");
    setPeriodColumn("");
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Dashboards</h1>
          <p className="mt-1 text-sm text-muted">
            Tableaux de bord KPI persistés : calculs déterministes sur vos fichiers CSV/XLSX,
            formule, unité, période, source et fraîcheur consultables.
          </p>
        </div>
        {detail ? (
          <div className="flex flex-wrap gap-2">
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void exportDashboard("json")}
              disabled={busy}
            >
              <Download className="h-4 w-4" /> Export JSON
            </Button>
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void exportDashboard("csv")}
              disabled={busy}
            >
              <Download className="h-4 w-4" /> Export CSV
            </Button>
          </div>
        ) : null}
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-base">
              <BarChart3 className="h-4 w-4 text-violet" />
              Nouveau tableau de bord
            </CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createDashboard} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
              <Input
                value={dashboardTitle}
                onChange={(event) => setDashboardTitle(event.target.value)}
                placeholder="Ex. : Suivi commercial 2026"
                aria-label="Titre du tableau de bord"
              />
              <Input
                value={dashboardDescription}
                onChange={(event) => setDashboardDescription(event.target.value)}
                placeholder="Description (facultatif)"
                aria-label="Description du tableau de bord"
              />
              <Button type="submit" disabled={busy || !dashboardTitle.trim()}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                Créer
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : (
        <Alert variant="info">
          Votre rôle permet de consulter les dashboards, mais pas de les modifier.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Tableaux de bord</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {dashboards === null ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : dashboards.length === 0 ? (
              <p className="p-3 text-sm text-muted">Aucun tableau de bord pour le moment.</p>
            ) : (
              dashboards.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void openDashboard(item.id)}
                  className={cn(
                    "w-full rounded-md px-2 py-2 text-left",
                    detail?.id === item.id ? "bg-primary/10" : "hover:bg-background/60",
                  )}
                >
                  <p className="line-clamp-2 text-sm font-medium">{item.title}</p>
                  <p className="mt-1 text-xs text-muted">
                    {item.dataset_count} jeu(x) · {item.kpi_count} KPI ·{" "}
                    {formatDate(item.updated_at)}
                  </p>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <div className="space-y-4">
          {!detail ? (
            <Card className="min-h-[320px]">
              <CardContent className="grid h-full place-items-center py-16 text-center text-sm text-muted">
                Sélectionnez un tableau de bord ou créez-en un nouveau.
              </CardContent>
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader className="border-b border-border/70">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <CardTitle>{detail.title}</CardTitle>
                      {detail.description ? (
                        <p className="mt-1 text-sm text-muted">{detail.description}</p>
                      ) : null}
                    </div>
                    {canWrite ? (
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => void removeDashboard()}
                        disabled={busy}
                      >
                        <Trash2 className="h-4 w-4" /> Supprimer
                      </Button>
                    ) : null}
                  </div>
                </CardHeader>
                <CardContent className="space-y-4 py-4">
                  <DatasetsSection
                    detail={detail}
                    documents={tabularDocuments}
                    datasetDocument={datasetDocument}
                    datasetSheet={datasetSheet}
                    busy={busy}
                    canWrite={canWrite}
                    onDocumentChange={setDatasetDocument}
                    onSheetChange={setDatasetSheet}
                    onSubmit={addDataset}
                    onDelete={removeDataset}
                    onExport={exportDataset}
                  />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="border-b border-border/70">
                  <CardTitle className="text-base">Indicateurs (KPI)</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4 py-4">
                  {detail.kpis.length === 0 ? (
                    <p className="text-sm text-muted">
                      Aucun KPI. Ajoutez un jeu de données puis définissez un indicateur.
                    </p>
                  ) : (
                    <div className="grid gap-3 xl:grid-cols-2">
                      {detail.kpis.map((kpi) => (
                        <KpiCard
                          key={kpi.id}
                          kpi={kpi}
                          canWrite={canWrite}
                          busy={busy}
                          onCompute={() => void recomputeKpi(kpi.id)}
                          onDelete={() => void removeKpi(kpi.id)}
                        />
                      ))}
                    </div>
                  )}

                  {canWrite && detail.datasets.length > 0 ? (
                    <form
                      onSubmit={createKpi}
                      className="space-y-3 rounded-lg border border-border/70 p-4"
                    >
                      <p className="flex items-center gap-2 text-sm font-medium">
                        <BarChart3 className="h-4 w-4 text-violet" />
                        Nouveau KPI déterministe
                      </p>

                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-dataset" className="text-sm font-medium">
                            Jeu de données
                          </label>
                          <select
                            id="kpi-dataset"
                            className={selectClass}
                            value={kpiDatasetId}
                            onChange={(event) => changeDataset(event.target.value)}
                          >
                            {detail.datasets.map((dataset) => (
                              <option key={dataset.id} value={dataset.id}>
                                {dataset.document_title}
                                {dataset.sheet_name ? ` · ${dataset.sheet_name}` : ""}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-name" className="text-sm font-medium">
                            Nom
                          </label>
                          <Input
                            id="kpi-name"
                            value={kpiName}
                            onChange={(event) => setKpiName(event.target.value)}
                            placeholder="Ex. : Montant total"
                          />
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-unit" className="text-sm font-medium">
                            Unité
                          </label>
                          <Input
                            id="kpi-unit"
                            value={kpiUnit}
                            onChange={(event) => setKpiUnit(event.target.value)}
                            placeholder="EUR, %, unités…"
                          />
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <label htmlFor="kpi-definition" className="text-sm font-medium">
                          Définition
                        </label>
                        <textarea
                          id="kpi-definition"
                          value={kpiDefinition}
                          onChange={(event) => setKpiDefinition(event.target.value)}
                          rows={2}
                          className={textareaClass}
                          placeholder="Décrivez ce que mesure l'indicateur."
                        />
                      </div>

                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-aggregation" className="text-sm font-medium">
                            Agrégation
                          </label>
                          <select
                            id="kpi-aggregation"
                            className={selectClass}
                            value={aggregation}
                            onChange={(event) => changeAggregation(event.target.value)}
                          >
                            {aggregations.map((item) => (
                              <option key={item.value} value={item.value}>
                                {item.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-column" className="text-sm font-medium">
                            Colonne
                          </label>
                          <select
                            id="kpi-column"
                            className={selectClass}
                            value={kpiColumn}
                            onChange={(event) => setKpiColumn(event.target.value)}
                          >
                            <option value="">—</option>
                            {availableColumns.map((column) => (
                              <option key={column.key} value={column.key}>
                                {column.key}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-group" className="text-sm font-medium">
                            Regrouper par (graphique)
                          </label>
                          <select
                            id="kpi-group"
                            className={selectClass}
                            value={groupBy}
                            onChange={(event) => setGroupBy(event.target.value)}
                          >
                            <option value="">—</option>
                            {(activeDataset?.columns ?? []).map((column) => (
                              <option key={column.key} value={column.key}>
                                {column.key}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>

                      <div className="space-y-1.5">
                        <label htmlFor="kpi-period-label" className="text-sm font-medium">
                          Période affichée (facultatif)
                        </label>
                        <Input
                          id="kpi-period-label"
                          value={kpiPeriodLabel}
                          onChange={(event) => setKpiPeriodLabel(event.target.value)}
                          placeholder="Ex. : Exercice 2026 (sinon déduite du filtre temporel)"
                        />
                      </div>

                      <div className="grid gap-3 sm:grid-cols-3">
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-filter-column" className="text-sm font-medium">
                            Filtre — colonne
                          </label>
                          <select
                            id="kpi-filter-column"
                            className={selectClass}
                            value={filterColumn}
                            onChange={(event) => setFilterColumn(event.target.value)}
                          >
                            <option value="">Aucun filtre</option>
                            {(activeDataset?.columns ?? []).map((column) => (
                              <option key={column.key} value={column.key}>
                                {column.key}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-filter-op" className="text-sm font-medium">
                            Opérateur
                          </label>
                          <select
                            id="kpi-filter-op"
                            className={selectClass}
                            value={filterOperator}
                            onChange={(event) => setFilterOperator(event.target.value)}
                          >
                            {filters.map((item) => (
                              <option key={item.value} value={item.value}>
                                {item.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-filter-value" className="text-sm font-medium">
                            Valeur
                          </label>
                          <Input
                            id="kpi-filter-value"
                            value={filterValue}
                            onChange={(event) => setFilterValue(event.target.value)}
                            placeholder={filterOperator === "in" ? "Nord, Sud" : "Nord"}
                          />
                        </div>
                      </div>

                      <div className="grid gap-3 sm:grid-cols-4">
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-period-column" className="text-sm font-medium">
                            Période — colonne date
                          </label>
                          <select
                            id="kpi-period-column"
                            className={selectClass}
                            value={periodColumn}
                            onChange={(event) => setPeriodColumn(event.target.value)}
                          >
                            <option value="">Aucune</option>
                            {dateColumns.map((column) => (
                              <option key={column.key} value={column.key}>
                                {column.key}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-granularity" className="text-sm font-medium">
                            Granularité
                          </label>
                          <select
                            id="kpi-granularity"
                            className={selectClass}
                            value={granularity}
                            onChange={(event) => setGranularity(event.target.value)}
                          >
                            {granularities.map((item) => (
                              <option key={item.value} value={item.value}>
                                {item.label}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="space-y-1.5">
                          <label htmlFor="kpi-period-value" className="text-sm font-medium">
                            Valeur
                          </label>
                          <Input
                            id="kpi-period-value"
                            value={periodValue}
                            onChange={(event) => setPeriodValue(event.target.value)}
                            placeholder={
                              granularity === "month"
                                ? "2026-02"
                                : granularity === "quarter"
                                  ? "2026-Q1"
                                  : "2026"
                            }
                          />
                        </div>
                        <label className="flex items-end gap-2 pb-2 text-sm">
                          <input
                            type="checkbox"
                            checked={comparePrevious}
                            onChange={(event) => setComparePrevious(event.target.checked)}
                            className="h-4 w-4"
                            disabled={!periodColumn}
                          />
                          Comparer à la période précédente
                        </label>
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <p className="text-xs text-muted">
                          Colonnes numériques : {numericColumns.map((c) => c.key).join(", ") || "aucune"}.
                        </p>
                        <Button
                          type="submit"
                          disabled={
                            busy || !kpiName.trim() || !kpiDefinition.trim() || !kpiColumn
                          }
                        >
                          {busy ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Plus className="h-4 w-4" />
                          )}
                          Calculer et enregistrer
                        </Button>
                      </div>
                    </form>
                  ) : null}
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function DatasetsSection({
  detail,
  documents,
  datasetDocument,
  datasetSheet,
  busy,
  canWrite,
  onDocumentChange,
  onSheetChange,
  onSubmit,
  onDelete,
  onExport,
}: {
  detail: DashboardDetail;
  documents: DocumentItem[];
  datasetDocument: string;
  datasetSheet: string;
  busy: boolean;
  canWrite: boolean;
  onDocumentChange: (value: string) => void;
  onSheetChange: (value: string) => void;
  onSubmit: (event: React.FormEvent) => void;
  onDelete: (datasetId: string) => void;
  onExport: (dataset: DashboardDataset) => void;
}) {
  return (
    <div className="space-y-4">
      <p className="flex items-center gap-2 text-sm font-medium">
        <Database className="h-4 w-4 text-teal" />
        Jeux de données ({detail.datasets.length})
      </p>

      {canWrite ? (
        <form onSubmit={onSubmit} className="grid gap-2 sm:grid-cols-[1fr_180px_auto]">
          <select
            className={selectClass}
            value={datasetDocument}
            onChange={(event) => onDocumentChange(event.target.value)}
            aria-label="Document tabulaire"
          >
            <option value="">Sélectionner un fichier CSV/XLSX prêt</option>
            {documents.map((document) => (
              <option key={document.id} value={document.id}>
                {document.title} ({document.extension})
              </option>
            ))}
          </select>
          <Input
            value={datasetSheet}
            onChange={(event) => onSheetChange(event.target.value)}
            placeholder="Feuille XLSX (optionnel)"
            aria-label="Nom de la feuille"
          />
          <Button type="submit" variant="secondary" disabled={busy || !datasetDocument}>
            <Plus className="h-4 w-4" /> Ajouter
          </Button>
        </form>
      ) : null}

      {detail.datasets.length === 0 ? (
        <p className="text-sm text-muted">
          Aucun jeu de données. Importez un CSV ou un XLSX dans Documents, puis ajoutez-le ici.
        </p>
      ) : (
        <div className="space-y-3">
          {detail.datasets.map((dataset) => (
            <div key={dataset.id} className="rounded-lg border border-border/70 p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="flex items-center gap-2 text-sm font-medium">
                    <FileSpreadsheet className="h-4 w-4 text-teal" />
                    {dataset.document_title}
                  </p>
                  <p className="text-xs text-muted">
                    {dataset.extension.toUpperCase()}
                    {dataset.sheet_name ? ` · feuille ${dataset.sheet_name}` : ""} · v
                    {dataset.version_number} · {dataset.row_count} ligne(s) ·{" "}
                    {dataset.column_count} colonne(s) · {dataset.missing_total} valeur(s)
                    manquante(s)
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-1">
                  {freshnessBadge(dataset.status)}
                  <Button
                    size="sm"
                    variant="ghost"
                    onClick={() => onExport(dataset)}
                    disabled={busy}
                  >
                    <Download className="h-4 w-4" /> CSV
                  </Button>
                  {canWrite ? (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => onDelete(dataset.id)}
                      disabled={busy}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  ) : null}
                </div>
              </div>

              <div className="mt-2 flex flex-wrap gap-1">
                {dataset.columns.map((column) => (
                  <Badge key={column.key} variant="neutral">
                    {column.key} · {kindLabels[column.kind] ?? column.kind}
                    {column.missing > 0 ? ` · ${column.missing} manquant(s)` : ""}
                  </Badge>
                ))}
              </div>

              {dataset.preview_rows.length > 0 ? (
                <div className="mt-2 overflow-x-auto">
                  <table className="w-full border-collapse text-xs">
                    <thead>
                      <tr>
                        {dataset.columns.map((column) => (
                          <th
                            key={column.key}
                            className="border border-border/60 bg-surface/60 px-2 py-1 text-left font-medium"
                          >
                            {column.key}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {dataset.preview_rows.slice(0, 5).map((row, rowIndex) => (
                        <tr key={rowIndex}>
                          {dataset.columns.map((column, columnIndex) => (
                            <td
                              key={column.key}
                              className="border border-border/60 px-2 py-1"
                            >
                              {row[columnIndex] === null ||
                              row[columnIndex] === undefined
                                ? "—"
                                : String(row[columnIndex])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : null}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function KpiCard({
  kpi,
  canWrite,
  busy,
  onCompute,
  onDelete,
}: {
  kpi: DashboardKpi;
  canWrite: boolean;
  busy: boolean;
  onCompute: () => void;
  onDelete: () => void;
}) {
  return (
    <div className="space-y-2 rounded-lg border border-border/70 p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="text-sm font-semibold">{kpi.name}</p>
          <p className="text-xs text-muted">{kpi.definition}</p>
        </div>
        <div className="flex items-center gap-1">
          {freshnessBadge(kpi.status)}
          {canWrite ? (
            <>
              <Button
                size="sm"
                variant="ghost"
                onClick={onCompute}
                disabled={busy}
                title="Recalculer"
              >
                <RefreshCw className="h-4 w-4" />
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={onDelete}
                disabled={busy}
                title="Supprimer"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </>
          ) : null}
        </div>
      </div>

      <div className="flex flex-wrap items-baseline gap-2">
        <span className="text-2xl font-semibold tracking-tight">
          {formatNumber(kpi.value)}
        </span>
        <span className="text-xs text-muted">{kpi.unit}</span>
        {kpi.delta !== null ? (
          <Badge variant={kpi.delta >= 0 ? "success" : "danger"}>
            {kpi.delta >= 0 ? "+" : ""}
            {formatNumber(kpi.delta)}
            {kpi.delta_pct !== null ? ` (${formatNumber(kpi.delta_pct)} %)` : ""}
          </Badge>
        ) : null}
      </div>

      <p className="text-xs text-muted">
        Période : {kpi.period} · Source : {kpi.source_document_title}
        {kpi.previous_value !== null
          ? ` · Précédent : ${formatNumber(kpi.previous_value)}`
          : ""}
      </p>
      <p className="rounded-md bg-background/60 px-2 py-1 font-mono text-[11px] text-muted">
        {kpi.formula}
      </p>
      <p className="text-[11px] text-muted">
        {kpi.row_count} ligne(s) retenue(s) ·{" "}
        {kpi.computed_at ? `calculé le ${formatDate(kpi.computed_at)}` : "non calculé"}
      </p>

      <KpiChart points={kpi.series} unit={kpi.unit} />
    </div>
  );
}
