"use client";

import { Check, Loader2, ShieldCheck, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Label, Skeleton } from "@/components/ui";
import { ApiError, api, type MarketplaceListing } from "@/lib/api";

export default function MarketplaceModerationPage() {
  const [items, setItems] = useState<MarketplaceListing[] | null>(null);
  const [reasons, setReasons] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setItems(await api.listMarketplaceModerationQueue());
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Chargement de la file impossible.");
      setItems([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function review(item: MarketplaceListing, decision: "approve" | "reject") {
    const reason = reasons[item.id]?.trim() ?? "";
    if (decision === "reject" && !reason) {
      setError("Indiquez un motif avant de rejeter l’annonce.");
      return;
    }
    setBusy(item.id);
    setError(null);
    try {
      if (decision === "approve") await api.approveMarketplaceListing(item.id);
      else await api.rejectMarketplaceListing(item.id, reason);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Décision impossible.");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <div className="flex items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight">Modération Marketplace</h1>
          <Badge variant="violet"><ShieldCheck className="mr-1 h-3 w-3" />Plateforme</Badge>
        </div>
        <p className="mt-1 text-sm text-muted">Vérifiez les workflows soumis avant leur publication dans le catalogue.</p>
      </header>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {items === null ? (
        <Skeleton className="h-48 w-full" />
      ) : items.length === 0 ? (
        <Card><CardContent className="py-8 text-center text-sm text-muted">Aucune annonce en attente.</CardContent></Card>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <Card key={item.id}>
              <CardHeader className="flex-row items-start justify-between gap-3">
                <div>
                  <CardTitle>{item.name}</CardTitle>
                  <p className="mt-1 text-sm text-muted">{item.category} · version {item.version}</p>
                </div>
                <Badge variant="warning">En attente</Badge>
              </CardHeader>
              <CardContent className="space-y-4">
                <p className="text-sm">{item.description}</p>
                <div className="rounded-lg border border-border/70 bg-background/60 p-3">
                  <p className="mb-2 text-xs font-medium text-muted">Étapes du workflow ({item.steps.length})</p>
                  <ol className="space-y-1 text-xs">
                    {item.steps.map((step, index) => (
                      <li key={`${step.type}-${index}`} className="rounded bg-surface px-2 py-1">
                        <span className="font-mono">{step.type}</span>
                        <pre className="mt-1 whitespace-pre-wrap break-words text-muted">{JSON.stringify(step.config, null, 2)}</pre>
                      </li>
                    ))}
                  </ol>
                </div>
                <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
                  <div>
                    <Label htmlFor={`reject-${item.id}`}>Motif de rejet (obligatoire pour rejeter)</Label>
                    <Input id={`reject-${item.id}`} value={reasons[item.id] ?? ""} onChange={(event) => setReasons((current) => ({ ...current, [item.id]: event.target.value }))} maxLength={1000} />
                  </div>
                  <Button variant="secondary" disabled={busy === item.id} onClick={() => void review(item, "reject")}>
                    {busy === item.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <X className="h-4 w-4" />}
                    Rejeter
                  </Button>
                  <Button disabled={busy === item.id} onClick={() => void review(item, "approve")}>
                    {busy === item.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <Check className="h-4 w-4" />}
                    Approuver
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
