"use client";

import { ArrowLeft, Download, RefreshCw, Search } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { AdminGate } from "@/components/admin/admin-gate";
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
import { saveBlob } from "@/lib/admin-helpers";
import { ApiError, api, type AuditLogItem, type AuditLogQuery } from "@/lib/api";

const actionLabels: Record<string, string> = {
  "admin.plan.create": "Offre créée",
  "admin.plan.update": "Offre mise à jour",
  "admin.subscription.assign": "Offre affectée à l'organisation",
  "auth.register": "Inscription",
  "auth.login": "Connexion",
  "auth.logout": "Déconnexion",
  "billing.payment.paid": "Paiement confirmé",
  "billing.payment.pending": "Paiement en attente",
  "billing.payment.failed": "Paiement échoué",
  "billing.payment.cancelled": "Paiement annulé",
};

const selectClass =
  "h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

function resultBadge(result: string) {
  if (result === "success") return <Badge variant="success">Succès</Badge>;
  if (result === "failure" || result === "failed") {
    return <Badge variant="danger">Échec</Badge>;
  }
  if (result === "denied" || result === "forbidden") {
    return <Badge variant="warning">Refusé</Badge>;
  }
  return <Badge variant="neutral">{result}</Badge>;
}

function AuditContent() {
  const [data, setData] = useState<{ items: AuditLogItem[]; total: number } | null>(
    null,
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<"csv" | "json" | null>(null);

  const [filters, setFilters] = useState({
    action: "",
    resource_type: "",
    result: "",
    q: "",
    date_from: "",
    date_to: "",
  });
  const [applied, setApplied] = useState<AuditLogQuery>({ limit: 25, offset: 0 });

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .listAdminAuditLogs(applied)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError ? err.message : "Journal d'audit indisponible.",
        );
        setData({ items: [], total: 0 });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [applied]);

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApplied({
      limit: 25,
      offset: 0,
      action: filters.action.trim() || undefined,
      resource_type: filters.resource_type.trim() || undefined,
      result: filters.result || undefined,
      q: filters.q.trim() || undefined,
      date_from: filters.date_from || undefined,
      date_to: filters.date_to || undefined,
    });
  }

  function resetFilters() {
    setFilters({
      action: "",
      resource_type: "",
      result: "",
      q: "",
      date_from: "",
      date_to: "",
    });
    setApplied({ limit: 25, offset: 0 });
  }

  async function handleExport(format: "csv" | "json") {
    setExportError(null);
    setExporting(format);
    try {
      const blob = await api.exportAdminAuditLogs(
        {
          action: applied.action,
          resource_type: applied.resource_type,
          result: applied.result,
          actor_id: applied.actor_id,
          q: applied.q,
          date_from: applied.date_from,
          date_to: applied.date_to,
        },
        format,
      );
      saveBlob(blob, `audit-logs.${format}`);
    } catch (err) {
      setExportError(
        err instanceof ApiError
          ? err.message
          : "Export du journal d'audit impossible.",
      );
    } finally {
      setExporting(null);
    }
  }

  const offset = applied.offset ?? 0;
  const limit = applied.limit ?? 25;
  const total = data?.total ?? 0;
  const hasPrevious = offset > 0;
  const hasNext = offset + limit < total;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <Link
          href="/admin"
          className="inline-flex items-center gap-1 text-xs text-muted hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Administration
        </Link>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Journal d&apos;audit</h1>
            <p className="mt-1 text-sm text-muted">
              Consultez les actions sensibles de votre organisation et exportez-les
              pour vos contrôles de conformité.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={exporting !== null}
              onClick={() => void handleExport("csv")}
            >
              <Download className="h-3.5 w-3.5" />
              {exporting === "csv" ? "Export…" : "Exporter CSV"}
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={exporting !== null}
              onClick={() => void handleExport("json")}
            >
              <Download className="h-3.5 w-3.5" />
              {exporting === "json" ? "Export…" : "Exporter JSON"}
            </Button>
          </div>
        </div>
      </div>

      {exportError ? <Alert variant="danger">{exportError}</Alert> : null}

      <Card>
        <CardHeader>
          <CardTitle>Filtres</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="space-y-3" onSubmit={applyFilters}>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              <div className="space-y-1.5">
                <Label htmlFor="audit-action">Action</Label>
                <select
                  id="audit-action"
                  className={selectClass}
                  value={filters.action}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, action: event.target.value }))
                  }
                >
                  <option value="">Toutes les actions</option>
                  {Object.entries(actionLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label} ({value})
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="audit-resource">Type de ressource</Label>
                <Input
                  id="audit-resource"
                  value={filters.resource_type}
                  onChange={(event) =>
                    setFilters((prev) => ({
                      ...prev,
                      resource_type: event.target.value,
                    }))
                  }
                  placeholder="plan, subscription…"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="audit-result">Résultat</Label>
                <select
                  id="audit-result"
                  className={selectClass}
                  value={filters.result}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, result: event.target.value }))
                  }
                >
                  <option value="">Tous les résultats</option>
                  <option value="success">Succès</option>
                  <option value="failure">Échec</option>
                  <option value="denied">Refusé</option>
                </select>
              </div>
              <div className="space-y-1.5 sm:col-span-2 lg:col-span-1">
                <Label htmlFor="audit-q">Recherche</Label>
                <Input
                  id="audit-q"
                  value={filters.q}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, q: event.target.value }))
                  }
                  placeholder="Action, auteur, ressource…"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="audit-from">Du</Label>
                <Input
                  id="audit-from"
                  type="date"
                  value={filters.date_from}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, date_from: event.target.value }))
                  }
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="audit-to">Au</Label>
                <Input
                  id="audit-to"
                  type="date"
                  value={filters.date_to}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, date_to: event.target.value }))
                  }
                />
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" disabled={loading}>
                <Search className="h-3.5 w-3.5" /> Filtrer
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={loading}
                onClick={resetFilters}
              >
                Réinitialiser
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                disabled={loading}
                onClick={() =>
                  setApplied((prev) => ({ ...prev, offset: prev.offset ?? 0 }))
                }
              >
                <RefreshCw className="h-3.5 w-3.5" /> Actualiser
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Card>
        <CardHeader className="flex-row items-center justify-between gap-3">
          <CardTitle>Évènements</CardTitle>
          {data ? (
            <span className="text-xs text-muted">
              {total === 0
                ? "Aucun résultat"
                : `${offset + 1}–${Math.min(offset + limit, total)} sur ${total}`}
            </span>
          ) : null}
        </CardHeader>
        <CardContent>
          {loading && data === null ? (
            <div className="space-y-2">
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
              <Skeleton className="h-14 w-full" />
            </div>
          ) : data === null || data.items.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted">
              Aucun évènement ne correspond aux filtres.
            </p>
          ) : (
            <ul className="divide-y divide-border">
              {data.items.map((item) => (
                <li key={item.id} className="space-y-2 py-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-sm font-medium">
                        {actionLabels[item.action] ?? item.action}
                      </p>
                      <p className="text-xs text-muted">
                        {item.actor_name || item.actor_email || "Système"}
                        {item.actor_email && item.actor_name
                          ? ` (${item.actor_email})`
                          : ""}{" "}
                        · {item.resource_type}
                        {item.resource_id ? ` · ${item.resource_id.slice(0, 8)}` : ""} ·{" "}
                        {formatDateTime(item.created_at)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-[11px] text-muted">
                        {item.action}
                      </span>
                      {resultBadge(item.result)}
                    </div>
                  </div>
                  {item.meta && Object.keys(item.meta).length > 0 ? (
                    <details className="rounded-lg border border-border bg-background px-3 py-2 text-xs">
                      <summary className="cursor-pointer text-muted">
                        Détails ({Object.keys(item.meta).length})
                      </summary>
                      <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px]">
                        {JSON.stringify(item.meta, null, 2)}
                      </pre>
                    </details>
                  ) : null}
                </li>
              ))}
            </ul>
          )}

          {data && data.items.length > 0 ? (
            <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-border pt-4">
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!hasPrevious || loading}
                onClick={() =>
                  setApplied((prev) => ({
                    ...prev,
                    offset: Math.max(0, (prev.offset ?? 0) - limit),
                  }))
                }
              >
                Précédent
              </Button>
              <span className="text-xs text-muted">
                Page {Math.floor(offset / limit) + 1} sur{" "}
                {Math.max(1, Math.ceil(total / limit))}
              </span>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                disabled={!hasNext || loading}
                onClick={() =>
                  setApplied((prev) => ({
                    ...prev,
                    offset: (prev.offset ?? 0) + limit,
                  }))
                }
              >
                Suivant
              </Button>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </div>
  );
}

export default function AdminAuditPage() {
  return (
    <AdminGate>
      <AuditContent />
    </AdminGate>
  );
}
