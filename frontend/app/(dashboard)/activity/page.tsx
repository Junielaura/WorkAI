"use client";

import { Activity } from "lucide-react";
import { useEffect, useState } from "react";

import { Alert, Badge, Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { ApiError, api, type ActivityEvent } from "@/lib/api";
import { formatDate } from "@/lib/utils";

const actionLabels: Record<string, string> = {
  "auth.register": "Inscription",
  "auth.login": "Connexion",
  "document.create": "Document ajouté",
  "document.cancel": "Traitement annulé",
  "document.retry": "Traitement relancé",
  "document.classification.update": "Classification corrigée",
  "task.create": "Tâche créée",
  "task.update": "Tâche mise à jour",
  "workflow.create": "Workflow créé",
  "workflow.publish": "Workflow publié",
  "workflow.run": "Workflow exécuté",
  "knowledge.create": "Article créé",
  "connector.create": "Connecteur créé",
  "connector.update": "Connecteur mis à jour",
  "marketplace.install": "Modèle installé",
};

export default function ActivityPage() {
  const [events, setEvents] = useState<ActivityEvent[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listActivity(100)
      .then((data) => setEvents(data.items))
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Journal indisponible.");
        setEvents([]);
      });
  }, []);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Activité</h1>
        <p className="mt-1 text-sm text-muted">
          Journal d&apos;audit de votre organisation : actions sensibles, exécutions et
          changements de configuration.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Activity className="h-4 w-4 text-teal" /> Dernières actions
          </CardTitle>
        </CardHeader>
        <CardContent>
          {events === null ? (
            <Skeleton className="h-40 w-full" />
          ) : events.length === 0 ? (
            <p className="py-6 text-center text-sm text-muted">Aucune activité enregistrée.</p>
          ) : (
            <ul className="divide-y divide-border">
              {events.map((event) => (
                <li key={event.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div>
                    <p className="text-sm font-medium">
                      {actionLabels[event.action] ?? event.action}
                    </p>
                    <p className="text-xs text-muted">
                      {event.resource_type}
                      {event.resource_id ? ` · ${event.resource_id.slice(0, 8)}` : ""} ·{" "}
                      {formatDate(event.created_at)}
                    </p>
                  </div>
                  <Badge variant={event.result === "success" ? "success" : "danger"}>
                    {event.result === "success" ? "Succès" : event.result}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
