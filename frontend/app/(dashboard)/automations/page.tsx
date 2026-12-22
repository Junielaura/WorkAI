"use client";

import { Bell, CheckCircle2, Loader2, Play, Plus, Send, Workflow } from "lucide-react";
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
  Label,
  Skeleton,
} from "@/components/ui";
import {
  ApiError,
  api,
  type WorkflowItem,
  type WorkflowRun,
  type WorkflowStep,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { formatDate } from "@/lib/utils";

type BuilderStep = {
  type: "create_task" | "notification";
  title: string;
  body: string;
  priority: string;
};

const statusVariants: Record<string, "neutral" | "success" | "warning"> = {
  draft: "neutral",
  published: "success",
  archived: "warning",
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) return err.message;
  return fallback;
}

function toPayload(step: BuilderStep): WorkflowStep {
  if (step.type === "create_task") {
    return {
      type: "create_task",
      config: { title: step.title, priority: step.priority },
    };
  }
  return {
    type: "notification",
    config: { title: step.title, body: step.body },
  };
}

export default function AutomationsPage() {
  const [workflows, setWorkflows] = useState<WorkflowItem[] | null>(null);
  const [runs, setRuns] = useState<Record<string, WorkflowRun[]>>({});
  const [simulation, setSimulation] = useState<Record<string, string[]>>({});
  const [validation, setValidation] = useState<Record<string, string[]>>({});
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [steps, setSteps] = useState<BuilderStep[]>([
    { type: "create_task", title: "", body: "", priority: "medium" },
  ]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canWrite = useMemo(
    () => ["owner", "admin", "collaborator"].includes(getSession()?.role ?? ""),
    [],
  );

  const load = useCallback(async () => {
    try {
      setWorkflows(await api.listWorkflows());
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les automatisations."));
      setWorkflows([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function updateStep(index: number, patch: Partial<BuilderStep>) {
    setSteps((current) =>
      current.map((step, position) => (position === index ? { ...step, ...patch } : step)),
    );
  }

  async function createWorkflow(event: React.FormEvent) {
    event.preventDefault();
    if (!name.trim() || steps.some((step) => !step.title.trim())) {
      setError("Un nom et un titre pour chaque étape sont requis.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await api.createWorkflow({
        name: name.trim(),
        description: description.trim() || null,
        steps: steps.map(toPayload),
      });
      setName("");
      setDescription("");
      setSteps([{ type: "create_task", title: "", body: "", priority: "medium" }]);
      await load();
      setNotice("Workflow créé en brouillon.");
    } catch (err) {
      setError(messageFor(err, "Création impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function validate(workflow: WorkflowItem) {
    setBusy(true);
    try {
      const result = await api.validateWorkflow(workflow.id);
      setValidation((current) => ({
        ...current,
        [workflow.id]: result.valid ? [] : result.errors,
      }));
      setNotice(result.valid ? "Workflow valide." : "Le workflow contient des erreurs.");
    } catch (err) {
      setError(messageFor(err, "Validation impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function simulate(workflow: WorkflowItem) {
    setBusy(true);
    try {
      const result = await api.simulateWorkflow(workflow.id);
      setSimulation((current) => ({
        ...current,
        [workflow.id]: result.actions.map((action) => action.summary),
      }));
    } catch (err) {
      setError(messageFor(err, "Simulation impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function publish(workflow: WorkflowItem) {
    setBusy(true);
    try {
      await api.publishWorkflow(workflow.id);
      await load();
      setNotice("Workflow publié.");
    } catch (err) {
      setError(messageFor(err, "Publication impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function run(workflow: WorkflowItem) {
    const key = window.prompt(
      "Clé d'idempotence (optionnelle) : une même clé ne rejoue pas le workflow.",
      "",
    );
    if (key === null) return;
    setBusy(true);
    try {
      const result = await api.runWorkflow(workflow.id, key.trim() || undefined);
      setRuns((current) => ({
        ...current,
        [workflow.id]: [result, ...(current[workflow.id] ?? [])],
      }));
      setNotice(
        result.status === "succeeded"
          ? "Workflow exécuté avec succès."
          : "Le workflow a échoué ; consultez l'erreur.",
      );
    } catch (err) {
      setError(messageFor(err, "Exécution impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function loadRuns(workflow: WorkflowItem) {
    try {
      const items = await api.listWorkflowRuns(workflow.id);
      setRuns((current) => ({ ...current, [workflow.id]: items }));
    } catch (err) {
      setError(messageFor(err, "Historique indisponible."));
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Automations</h1>
        <p className="mt-1 text-sm text-muted">
          Composez des workflows déterministes : création de tâches, notifications, validation,
          simulation et exécution idempotente.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle>Nouveau workflow</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="space-y-4" onSubmit={createWorkflow}>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <Label htmlFor="workflow-name">Nom</Label>
                  <Input
                    id="workflow-name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Préparer le comité mensuel"
                    required
                  />
                </div>
                <div>
                  <Label htmlFor="workflow-description">Description</Label>
                  <Input
                    id="workflow-description"
                    value={description}
                    onChange={(e) => setDescription(e.target.value)}
                    placeholder="Optionnelle"
                  />
                </div>
              </div>

              <div className="space-y-3">
                {steps.map((step, index) => (
                  <div key={index} className="rounded-lg border border-border p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="blue">Étape {index + 1}</Badge>
                      <select
                        aria-label={`Type de l'étape ${index + 1}`}
                        className="h-9 rounded-md border border-border bg-surface px-2 text-sm"
                        value={step.type}
                        onChange={(e) =>
                          updateStep(index, {
                            type: e.target.value as BuilderStep["type"],
                          })
                        }
                      >
                        <option value="create_task">Créer une tâche</option>
                        <option value="notification">Envoyer une notification</option>
                      </select>
                      {steps.length > 1 ? (
                        <Button
                          type="button"
                          size="sm"
                          variant="ghost"
                          onClick={() =>
                            setSteps((current) =>
                              current.filter((_, position) => position !== index),
                            )
                          }
                        >
                          Retirer
                        </Button>
                      ) : null}
                    </div>
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      <div>
                        <Label htmlFor={`step-title-${index}`}>Titre</Label>
                        <Input
                          id={`step-title-${index}`}
                          value={step.title}
                          onChange={(e) => updateStep(index, { title: e.target.value })}
                          required
                        />
                      </div>
                      {step.type === "create_task" ? (
                        <div>
                          <Label htmlFor={`step-priority-${index}`}>Priorité</Label>
                          <select
                            id={`step-priority-${index}`}
                            className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                            value={step.priority}
                            onChange={(e) => updateStep(index, { priority: e.target.value })}
                          >
                            <option value="low">Basse</option>
                            <option value="medium">Moyenne</option>
                            <option value="high">Haute</option>
                            <option value="urgent">Urgente</option>
                          </select>
                        </div>
                      ) : (
                        <div>
                          <Label htmlFor={`step-body-${index}`}>Message</Label>
                          <Input
                            id={`step-body-${index}`}
                            value={step.body}
                            onChange={(e) => updateStep(index, { body: e.target.value })}
                            required
                          />
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() =>
                    setSteps((current) => [
                      ...current,
                      { type: "create_task", title: "", body: "", priority: "medium" },
                    ])
                  }
                >
                  <Plus className="h-4 w-4" /> Étape tâche
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() =>
                    setSteps((current) => [
                      ...current,
                      { type: "notification", title: "", body: "", priority: "medium" },
                    ])
                  }
                >
                  <Bell className="h-4 w-4" /> Étape notification
                </Button>
                <Button type="submit" disabled={busy}>
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Workflow className="h-4 w-4" />}
                  Créer le workflow
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <div className="space-y-3">
        {workflows === null ? (
          <Skeleton className="h-32 w-full" />
        ) : workflows.length === 0 ? (
          <Card>
            <CardContent className="py-8 text-center text-sm text-muted">
              Aucun workflow pour le moment.
            </CardContent>
          </Card>
        ) : (
          workflows.map((workflow) => (
            <Card key={workflow.id}>
              <CardHeader className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <CardTitle>{workflow.name}</CardTitle>
                    <Badge variant={statusVariants[workflow.status] ?? "neutral"}>
                      {workflow.status === "draft"
                        ? "Brouillon"
                        : workflow.status === "published"
                          ? "Publié"
                          : workflow.status}
                    </Badge>
                    <Badge variant="neutral">v{workflow.version}</Badge>
                  </div>
                  <p className="mt-1 text-xs text-muted">
                    {workflow.description || "Sans description"} ·{" "}
                    {workflow.steps.length} étape(s)
                  </p>
                </div>
                <div className="flex flex-wrap gap-1">
                  <Button size="sm" variant="secondary" onClick={() => void validate(workflow)} disabled={busy}>
                    Valider
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => void simulate(workflow)} disabled={busy}>
                    Simuler
                  </Button>
                  {canWrite && workflow.status === "draft" ? (
                    <Button size="sm" onClick={() => void publish(workflow)} disabled={busy}>
                      <CheckCircle2 className="h-4 w-4" /> Publier
                    </Button>
                  ) : null}
                  {canWrite && workflow.status === "published" ? (
                    <Button size="sm" onClick={() => void run(workflow)} disabled={busy}>
                      <Play className="h-4 w-4" /> Exécuter
                    </Button>
                  ) : null}
                  <Button size="sm" variant="ghost" onClick={() => void loadRuns(workflow)} disabled={busy}>
                    Historique
                  </Button>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                <ol className="space-y-1 text-sm">
                  {workflow.steps.map((step, index) => (
                    <li key={index} className="flex items-center gap-2 text-muted">
                      <Send className="h-3.5 w-3.5" />
                      <span className="font-medium text-foreground">
                        {step.type === "create_task" ? "Tâche" : "Notification"}
                      </span>
                      {String(step.config.title ?? "")}
                    </li>
                  ))}
                </ol>
                {validation[workflow.id]?.length ? (
                  <Alert variant="danger">{validation[workflow.id].join(" · ")}</Alert>
                ) : null}
                {simulation[workflow.id] ? (
                  <div className="rounded-lg border border-border p-3 text-sm">
                    <p className="mb-1 font-medium">Simulation</p>
                    <ul className="list-inside list-disc text-muted">
                      {simulation[workflow.id].map((action, index) => (
                        <li key={index}>{action}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}
                {runs[workflow.id]?.length ? (
                  <div className="space-y-2">
                    <p className="text-sm font-medium">Exécutions</p>
                    {runs[workflow.id].map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-2 text-xs"
                      >
                        <span>{formatDate(item.started_at)}</span>
                        <Badge variant={item.status === "succeeded" ? "success" : "danger"}>
                          {item.status}
                        </Badge>
                        {item.idempotency_key ? (
                          <span className="text-muted">clé : {item.idempotency_key}</span>
                        ) : null}
                        {item.error_message ? (
                          <span className="text-danger">{item.error_message}</span>
                        ) : null}
                      </div>
                    ))}
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
