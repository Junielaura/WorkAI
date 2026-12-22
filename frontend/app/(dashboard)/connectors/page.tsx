"use client";

import { Loader2, Plug, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Label, Skeleton } from "@/components/ui";
import { ApiError, api, type Connector } from "@/lib/api";

export default function ConnectorsPage() {
  const [connectors, setConnectors] = useState<Connector[] | null>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState("webhook");
  const [config, setConfig] = useState('{\n  "url": "https://example.com/hook"\n}');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setConnectors(await api.listConnectors());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Chargement impossible.");
      setConnectors([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const parsed = JSON.parse(config || "{}") as Record<string, unknown>;
      await api.createConnector({ name: name.trim(), kind, config: parsed });
      setName("");
      await load();
    } catch (err) {
      setError(
        err instanceof SyntaxError
          ? "La configuration doit être un JSON valide."
          : err instanceof ApiError
            ? err.message
            : "Création impossible.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function toggle(connector: Connector) {
    setBusy(true);
    try {
      await api.updateConnector(connector.id, {
        status: connector.status === "active" ? "disabled" : "active",
      });
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Mise à jour impossible.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(connector: Connector) {
    if (!window.confirm(`Supprimer « ${connector.name} » ?`)) return;
    setBusy(true);
    try {
      await api.deleteConnector(connector.id);
      await load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Suppression impossible.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Connecteurs</h1>
        <p className="mt-1 text-sm text-muted">
          Déclarez vos points d&apos;intégration (webhook, HTTP, CSV, manuel). Les appels sortants
          restent désactivés tant qu&apos;un connecteur n&apos;est pas validé par votre équipe.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Card>
        <CardHeader>
          <CardTitle>Nouveau connecteur</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="grid gap-3 md:grid-cols-[1fr_180px]" onSubmit={create}>
            <div>
              <Label htmlFor="connector-name">Nom</Label>
              <Input
                id="connector-name"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
            </div>
            <div>
              <Label htmlFor="connector-kind">Type</Label>
              <select
                id="connector-kind"
                className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                value={kind}
                onChange={(e) => setKind(e.target.value)}
              >
                <option value="webhook">Webhook</option>
                <option value="http">HTTP</option>
                <option value="csv">CSV</option>
                <option value="manual">Manuel</option>
              </select>
            </div>
            <div className="md:col-span-2">
              <Label htmlFor="connector-config">Configuration JSON</Label>
              <textarea
                id="connector-config"
                className="min-h-24 w-full rounded-lg border border-border bg-surface px-3 py-2 font-mono text-xs"
                value={config}
                onChange={(e) => setConfig(e.target.value)}
              />
            </div>
            <div className="md:col-span-2">
              <Button type="submit" disabled={busy}>
                {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plug className="h-4 w-4" />}
                Déclarer le connecteur
              </Button>
            </div>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {connectors === null ? (
          <Skeleton className="h-24 w-full" />
        ) : connectors.length === 0 ? (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted">
              Aucun connecteur déclaré.
            </CardContent>
          </Card>
        ) : (
          connectors.map((connector) => (
            <Card key={connector.id}>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 py-4">
                <div>
                  <div className="flex items-center gap-2">
                    <p className="font-medium">{connector.name}</p>
                    <Badge variant={connector.status === "active" ? "success" : "neutral"}>
                      {connector.status === "active" ? "Actif" : "Désactivé"}
                    </Badge>
                    <Badge variant="blue">{connector.kind}</Badge>
                  </div>
                  <p className="mt-1 font-mono text-xs text-muted">
                    {JSON.stringify(connector.config)}
                  </p>
                </div>
                <div className="flex gap-1">
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => void toggle(connector)}>
                    {connector.status === "active" ? "Désactiver" : "Activer"}
                  </Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => void remove(connector)}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
