"use client";

import { Check, Loader2, Play, ShieldCheck, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Skeleton,
} from "@/components/ui";
import {
  ApiError,
  api,
  type Agent,
  type DocumentItem,
  type MissionDetail,
  type MissionStep,
  type MissionSummary,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { cn, formatDate } from "@/lib/utils";

const missionStatus: Record<string, { label: string; variant: "neutral" | "blue" | "violet" | "success" | "warning" | "danger" }> = {
  planning: { label: "Planification", variant: "neutral" },
  running: { label: "En cours", variant: "blue" },
  awaiting_approval: { label: "À valider", variant: "warning" },
  completed: { label: "Terminé", variant: "success" },
  rejected: { label: "Rejeté", variant: "danger" },
  failed: { label: "Échec", variant: "danger" },
};

const stepStatus: Record<string, { label: string; variant: "neutral" | "blue" | "success" | "warning" | "danger" }> = {
  pending: { label: "En attente", variant: "neutral" },
  running: { label: "En cours", variant: "blue" },
  completed: { label: "Terminé", variant: "success" },
  awaiting_approval: { label: "À valider", variant: "warning" },
  approved: { label: "Approuvé", variant: "success" },
  rejected: { label: "Rejeté", variant: "danger" },
  failed: { label: "Échec", variant: "danger" },
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

function agentName(agents: Agent[], key: string): string {
  return agents.find((agent) => agent.key === key)?.name ?? key;
}

export default function CopilotPage() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [missions, setMissions] = useState<MissionSummary[] | null>(null);
  const [selected, setSelected] = useState<MissionDetail | null>(null);
  const [objective, setObjective] = useState("");
  const [scope, setScope] = useState<string[]>([]);
  const [creating, setCreating] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const role = getSession()?.role ?? "";
  const canWrite = ["owner", "admin", "collaborator"].includes(role);
  const canValidate = ["owner", "admin", "validator"].includes(role);

  const loadMissions = useCallback(async () => {
    try {
      const items = await api.listMissions();
      setMissions(items);
      return items;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les missions."));
      setMissions([]);
      return [];
    }
  }, []);

  const openMission = useCallback(async (missionId: string) => {
    try {
      setSelected(await api.getMission(missionId));
    } catch (err) {
      setError(messageFor(err, "Impossible de charger la mission."));
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .listAgents()
      .then((items) => {
        if (active) setAgents(items);
      })
      .catch(() => undefined);
    api
      .listDocuments({ status: "ready", limit: 100 })
      .then((result) => {
        if (active) setDocuments(result.items);
      })
      .catch(() => undefined);
    void loadMissions().then((items) => {
      if (active && items.length > 0) void openMission(items[0].id);
    });
    return () => {
      active = false;
    };
  }, [loadMissions, openMission]);

  async function createMission(event: React.FormEvent) {
    event.preventDefault();
    const clean = objective.trim();
    if (clean.length < 3 || creating) return;
    setCreating(true);
    setError(null);
    setNotice(null);
    try {
      const mission = await api.createMission(clean, scope);
      setObjective("");
      setScope([]);
      setSelected(mission);
      await loadMissions();
      setNotice(
        mission.status === "failed"
          ? "Mission interrompue : aucune source pertinente."
          : "Mission exécutée. Le livrable final attend une validation humaine.",
      );
    } catch (err) {
      setError(messageFor(err, "La mission n'a pas pu être lancée."));
    } finally {
      setCreating(false);
    }
  }

  async function validate(action: "approve" | "reject") {
    if (!selected || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const updated =
        action === "approve"
          ? await api.approveMission(selected.id)
          : await api.rejectMission(selected.id);
      setSelected(updated);
      await loadMissions();
      setNotice(
        action === "approve"
          ? "Livrable validé. La mission est terminée."
          : "Livrable rejeté. La mission est clôturée.",
      );
    } catch (err) {
      setError(messageFor(err, "La validation a échoué."));
    } finally {
      setBusy(false);
    }
  }

  function toggleDocument(documentId: string) {
    setScope((prev) =>
      prev.includes(documentId)
        ? prev.filter((item) => item !== documentId)
        : [...prev, documentId],
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Copilot multi-agents</h1>
        <p className="mt-1 text-sm text-muted">
          Confiez un objectif à une équipe d&apos;agents. Le livrable final exige votre
          validation.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Nouvelle mission</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={createMission} className="space-y-3">
              <label htmlFor="mission-objective" className="text-sm font-medium">
                Objectif
              </label>
              <textarea
                id="mission-objective"
                value={objective}
                onChange={(event) => setObjective(event.target.value)}
                rows={3}
                placeholder="Ex. : Synthétiser la progression des revenus 2026 et proposer trois actions."
                className="w-full rounded-md border border-border bg-background px-3 py-2 text-sm outline-none focus-visible:ring-2 focus-visible:ring-primary/40"
              />

              {documents.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-sm font-medium">Restreindre aux documents (facultatif)</p>
                  <div className="grid gap-1 sm:grid-cols-2">
                    {documents.map((document) => (
                      <label
                        key={document.id}
                        className="flex items-center gap-2 rounded-md border border-border/60 px-2 py-1.5 text-sm"
                      >
                        <input
                          type="checkbox"
                          checked={scope.includes(document.id)}
                          onChange={() => toggleDocument(document.id)}
                          className="h-4 w-4"
                        />
                        <span className="truncate">{document.title}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ) : null}

              <div className="flex flex-wrap items-center gap-1.5">
                {agents.map((agent) => (
                  <span
                    key={agent.key}
                    title={`${agent.description} Outils : ${agent.tools.join(", ") || "aucun"}. Budget : ${agent.max_tokens} tokens/étape.`}
                  >
                    <Badge variant="neutral">
                      {agent.name}
                      {agent.max_tokens > 0 ? ` · ≤ ${agent.max_tokens} tok` : ""}
                    </Badge>
                  </span>
                ))}
              </div>

              <div className="flex items-center justify-between gap-2">
                <p className="text-xs text-muted">
                  Chaque agent a un périmètre, des outils autorisés et un budget bornés.
                  Aucune donnée extérieure n&apos;est utilisée.
                </p>
                <Button type="submit" disabled={creating || objective.trim().length < 3}>
                  {creating ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Play className="h-4 w-4" />
                  )}
                  Lancer la mission
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : (
        <Alert variant="info">
          Votre rôle permet de consulter les missions, mais pas d&apos;en lancer.
        </Alert>
      )}

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Missions</CardTitle>
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {missions === null ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-12 w-full" />
                <Skeleton className="h-12 w-full" />
              </div>
            ) : missions.length === 0 ? (
              <p className="p-3 text-sm text-muted">Aucune mission pour le moment.</p>
            ) : (
              missions.map((mission) => {
                const status = missionStatus[mission.status] ?? {
                  label: mission.status,
                  variant: "neutral" as const,
                };
                return (
                  <button
                    key={mission.id}
                    type="button"
                    onClick={() => void openMission(mission.id)}
                    className={cn(
                      "w-full rounded-md px-2 py-2 text-left",
                      selected?.id === mission.id ? "bg-primary/10" : "hover:bg-background/60",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <p className="line-clamp-2 text-sm font-medium">{mission.objective}</p>
                      <Badge variant={status.variant}>{status.label}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted">{formatDate(mission.created_at)}</p>
                  </button>
                );
              })
            )}
          </CardContent>
        </Card>

        <Card className="min-h-[480px]">
          <CardHeader className="border-b border-border/70">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <CardTitle className="text-base">
                {selected ? selected.objective : "Sélectionnez une mission"}
              </CardTitle>
              {selected
                ? (() => {
                    const status = missionStatus[selected.status] ?? {
                      label: selected.status,
                      variant: "neutral" as const,
                    };
                    return <Badge variant={status.variant}>{status.label}</Badge>;
                  })()
                : null}
            </div>
          </CardHeader>
          <CardContent className="space-y-4 py-4">
            {!selected ? (
              <p className="text-sm text-muted">
                Choisissez une mission dans la liste ou lancez-en une nouvelle.
              </p>
            ) : (
              <>
                {selected.error_message ? (
                  <Alert variant="warning">{selected.error_message}</Alert>
                ) : null}

                <ol className="space-y-3">
                  {selected.steps.map((step) => (
                    <StepItem key={step.id} step={step} agents={agents} />
                  ))}
                </ol>

                {selected.status === "awaiting_approval" ? (
                  <div className="flex flex-wrap items-center gap-2 rounded-lg border border-warning/30 bg-warning/10 p-3">
                    <ShieldCheck className="h-4 w-4 text-warning" />
                    <p className="flex-1 text-sm">
                      Le livrable final attend une validation humaine.
                    </p>
                    {canValidate ? (
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          onClick={() => void validate("approve")}
                          disabled={busy}
                        >
                          {busy ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Check className="h-4 w-4" />
                          )}
                          Approuver
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void validate("reject")}
                          disabled={busy}
                        >
                          <X className="h-4 w-4" />
                          Rejeter
                        </Button>
                      </div>
                    ) : (
                      <Badge variant="warning">Validation réservée aux validateurs</Badge>
                    )}
                  </div>
                ) : null}
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

function StepItem({ step, agents }: { step: MissionStep; agents: Agent[] }) {
  const status = stepStatus[step.status] ?? {
    label: step.status,
    variant: "neutral" as const,
  };
  return (
    <li className="rounded-lg border border-border/70 bg-background/50 p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge variant="violet">{agentName(agents, step.agent)}</Badge>
          <span className="text-sm font-medium">{step.title}</span>
        </div>
        <Badge variant={status.variant}>{status.label}</Badge>
      </div>
      {step.output_text ? (
        <p className="mt-2 whitespace-pre-wrap text-sm text-muted">{step.output_text}</p>
      ) : null}
      {step.provider ? (
        <p className="mt-2 text-[11px] text-muted">
          {step.provider} · {step.model} · {step.prompt_tokens + step.completion_tokens} tokens ·{" "}
          {step.latency_ms} ms
        </p>
      ) : null}
    </li>
  );
}
