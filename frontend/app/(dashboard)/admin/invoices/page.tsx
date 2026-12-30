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
import { formatAmountCents, saveBlob } from "@/lib/admin-helpers";
import {
  ApiError,
  api,
  type AdminInvoice,
  type AdminInvoiceQuery,
} from "@/lib/api";

const statusLabels: Record<string, string> = {
  paid: "Payée",
  pending: "En attente",
  issued: "Émise",
  open: "Ouverte",
  void: "Annulée",
  draft: "Brouillon",
  failed: "Échec",
  refunded: "Remboursée",
};

const selectClass =
  "h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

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

function statusBadge(status: string) {
  const label = statusLabels[status] ?? status;
  if (status === "paid") return <Badge variant="success">{label}</Badge>;
  if (status === "pending") return <Badge variant="warning">{label}</Badge>;
  if (status === "failed" || status === "void") {
    return <Badge variant="danger">{label}</Badge>;
  }
  if (status === "issued" || status === "open") {
    return <Badge variant="blue">{label}</Badge>;
  }
  if (status === "refunded") return <Badge variant="teal">{label}</Badge>;
  return <Badge variant="neutral">{label}</Badge>;
}

function InvoicesContent() {
  const [data, setData] = useState<{
    items: AdminInvoice[];
    total: number;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);
  const [exporting, setExporting] = useState<string | null>(null);

  const [filters, setFilters] = useState({
    status: "",
    q: "",
    date_from: "",
    date_to: "",
  });
  const [applied, setApplied] = useState<AdminInvoiceQuery>({ limit: 25, offset: 0 });

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<AdminInvoice | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .listAdminInvoices(applied)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err instanceof ApiError ? err.message : "Liste des factures indisponible.",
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

  useEffect(() => {
    if (!selectedId) {
      setDetail(null);
      setDetailError(null);
      return;
    }
    let active = true;
    setDetailLoading(true);
    setDetailError(null);
    api
      .getAdminInvoice(selectedId)
      .then((invoice) => {
        if (active) setDetail(invoice);
      })
      .catch((err) => {
        if (!active) return;
        setDetailError(
          err instanceof ApiError ? err.message : "Détail de la facture indisponible.",
        );
        setDetail(null);
      })
      .finally(() => {
        if (active) setDetailLoading(false);
      });
    return () => {
      active = false;
    };
  }, [selectedId]);

  function applyFilters(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApplied({
      limit: 25,
      offset: 0,
      status: filters.status || undefined,
      q: filters.q.trim() || undefined,
      date_from: filters.date_from || undefined,
      date_to: filters.date_to || undefined,
    });
  }

  function resetFilters() {
    setFilters({ status: "", q: "", date_from: "", date_to: "" });
    setApplied({ limit: 25, offset: 0 });
  }

  async function handleListExport(format: "csv" | "json") {
    setExportError(null);
    setExporting(`list-${format}`);
    try {
      const blob = await api.exportAdminInvoices(
        {
          status: applied.status,
          q: applied.q,
          date_from: applied.date_from,
          date_to: applied.date_to,
        },
        format,
      );
      saveBlob(blob, `invoices.${format}`);
    } catch (err) {
      setExportError(
        err instanceof ApiError ? err.message : "Export des factures impossible.",
      );
    } finally {
      setExporting(null);
    }
  }

  async function handleDetailExport(invoice: AdminInvoice, format: "csv" | "json") {
    setExportError(null);
    setExporting(`detail-${format}`);
    try {
      const blob = await api.exportAdminInvoice(invoice.id, format);
      saveBlob(blob, `invoice-${invoice.number}.${format}`);
    } catch (err) {
      setExportError(
        err instanceof ApiError ? err.message : "Export de la facture impossible.",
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
  const activeInvoice = detail ?? data?.items.find((item) => item.id === selectedId) ?? null;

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
            <h1 className="text-2xl font-semibold tracking-tight">
              Journaux et factures
            </h1>
            <p className="mt-1 text-sm text-muted">
              Consultez les factures émises pour votre organisation et exportez-les
              en CSV ou JSON.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={exporting !== null}
              onClick={() => void handleListExport("csv")}
            >
              <Download className="h-3.5 w-3.5" />
              {exporting === "list-csv" ? "Export…" : "Exporter CSV"}
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={exporting !== null}
              onClick={() => void handleListExport("json")}
            >
              <Download className="h-3.5 w-3.5" />
              {exporting === "list-json" ? "Export…" : "Exporter JSON"}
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
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="space-y-1.5">
                <Label htmlFor="invoice-status">Statut</Label>
                <select
                  id="invoice-status"
                  className={selectClass}
                  value={filters.status}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, status: event.target.value }))
                  }
                >
                  <option value="">Tous les statuts</option>
                  {Object.entries(statusLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
              <div className="space-y-1.5 lg:col-span-2">
                <Label htmlFor="invoice-q">Recherche</Label>
                <Input
                  id="invoice-q"
                  value={filters.q}
                  onChange={(event) =>
                    setFilters((prev) => ({ ...prev, q: event.target.value }))
                  }
                  placeholder="Numéro, référence, description…"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="space-y-1.5">
                  <Label htmlFor="invoice-from">Du</Label>
                  <Input
                    id="invoice-from"
                    type="date"
                    value={filters.date_from}
                    onChange={(event) =>
                      setFilters((prev) => ({
                        ...prev,
                        date_from: event.target.value,
                      }))
                    }
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="invoice-to">Au</Label>
                  <Input
                    id="invoice-to"
                    type="date"
                    value={filters.date_to}
                    onChange={(event) =>
                      setFilters((prev) => ({ ...prev, date_to: event.target.value }))
                    }
                  />
                </div>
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

      <div className="grid gap-4 lg:grid-cols-[1.3fr_1fr]">
        <Card>
          <CardHeader className="flex-row items-center justify-between gap-3">
            <CardTitle>Factures</CardTitle>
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
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
                <Skeleton className="h-16 w-full" />
              </div>
            ) : data === null || data.items.length === 0 ? (
              <p className="py-6 text-center text-sm text-muted">
                Aucune facture ne correspond aux filtres.
              </p>
            ) : (
              <ul className="space-y-2">
                {data.items.map((invoice) => (
                  <li key={invoice.id}>
                    <button
                      type="button"
                      className={`w-full rounded-lg border p-3 text-left transition ${
                        selectedId === invoice.id
                          ? "border-blue bg-blue/5"
                          : "border-border hover:bg-background"
                      }`}
                      onClick={() => setSelectedId(invoice.id)}
                    >
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="font-mono text-sm font-medium">
                            {invoice.number}
                          </p>
                          <p className="mt-0.5 text-xs text-muted">
                            {formatDateTime(invoice.issued_at)}
                            {invoice.description ? ` · ${invoice.description}` : ""}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-medium">
                            {formatAmountCents(invoice.amount_cents, invoice.currency)}
                          </span>
                          {statusBadge(invoice.status)}
                        </div>
                      </div>
                    </button>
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

        <Card className="lg:sticky lg:top-6 lg:self-start">
          <CardHeader className="flex-row items-start justify-between gap-2">
            <CardTitle>Détail de la facture</CardTitle>
            {activeInvoice ? (
              <div className="flex gap-1.5">
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={exporting !== null}
                  onClick={() => void handleDetailExport(activeInvoice, "csv")}
                >
                  CSV
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={exporting !== null}
                  onClick={() => void handleDetailExport(activeInvoice, "json")}
                >
                  JSON
                </Button>
              </div>
            ) : null}
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {!selectedId ? (
              <p className="text-muted">
                Sélectionnez une facture dans la liste pour consulter son détail.
              </p>
            ) : detailError ? (
              <Alert variant="danger">{detailError}</Alert>
            ) : detailLoading && !activeInvoice ? (
              <Skeleton className="h-48 w-full" />
            ) : activeInvoice ? (
              <>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-medium">{activeInvoice.number}</span>
                  {statusBadge(activeInvoice.status)}
                </div>
                <div className="flex justify-between gap-3">
                  <span className="text-muted">Montant</span>
                  <span className="font-medium">
                    {formatAmountCents(
                      activeInvoice.amount_cents,
                      activeInvoice.currency,
                    )}
                  </span>
                </div>
                {activeInvoice.description ? (
                  <div className="flex justify-between gap-3">
                    <span className="text-muted">Description</span>
                    <span className="text-right">{activeInvoice.description}</span>
                  </div>
                ) : null}
                <div className="flex justify-between gap-3">
                  <span className="text-muted">Prestataire</span>
                  <span>{activeInvoice.provider}</span>
                </div>
                {activeInvoice.provider_invoice_id ? (
                  <div className="flex justify-between gap-3">
                    <span className="text-muted">Réf. fournisseur</span>
                    <span className="font-mono text-xs">
                      {activeInvoice.provider_invoice_id}
                    </span>
                  </div>
                ) : null}
                <div className="flex justify-between gap-3">
                  <span className="text-muted">Émise le</span>
                  <span>{formatDateTime(activeInvoice.issued_at)}</span>
                </div>
                <div className="flex justify-between gap-3">
                  <span className="text-muted">Payée le</span>
                  <span>{formatDateTime(activeInvoice.paid_at)}</span>
                </div>
                {activeInvoice.payment_reference ? (
                  <div className="flex justify-between gap-3">
                    <span className="text-muted">Référence paiement</span>
                    <span className="font-mono text-xs">
                      {activeInvoice.payment_reference}
                    </span>
                  </div>
                ) : null}
                {activeInvoice.payment_kind || activeInvoice.payment_status ? (
                  <div className="flex justify-between gap-3">
                    <span className="text-muted">Paiement</span>
                    <span>
                      {[activeInvoice.payment_kind, activeInvoice.payment_status]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </div>
                ) : null}
                {activeInvoice.plan_code || activeInvoice.pack_code ? (
                  <div className="flex justify-between gap-3">
                    <span className="text-muted">Produit</span>
                    <span>
                      {[
                        activeInvoice.plan_code
                          ? `Offre ${activeInvoice.plan_code}`
                          : null,
                        activeInvoice.pack_code
                          ? `Pack ${activeInvoice.pack_code}`
                          : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </span>
                  </div>
                ) : null}
                {activeInvoice.meta && Object.keys(activeInvoice.meta).length > 0 ? (
                  <details className="rounded-lg border border-border bg-background px-3 py-2 text-xs">
                    <summary className="cursor-pointer text-muted">Métadonnées</summary>
                    <pre className="mt-2 max-h-48 overflow-auto whitespace-pre-wrap break-words font-mono text-[11px]">
                      {JSON.stringify(activeInvoice.meta, null, 2)}
                    </pre>
                  </details>
                ) : null}
              </>
            ) : (
              <p className="text-muted">Facture introuvable.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

export default function AdminInvoicesPage() {
  return (
    <AdminGate>
      <InvoicesContent />
    </AdminGate>
  );
}
