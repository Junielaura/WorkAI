"use client";

import { Loader2, Plus, Trash2, X } from "lucide-react";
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
  type Member,
  type TaskComment,
  type TaskItem,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { formatDate } from "@/lib/utils";

const statuses = [
  { value: "todo", label: "À faire" },
  { value: "in_progress", label: "En cours" },
  { value: "review", label: "En revue" },
  { value: "done", label: "Terminé" },
  { value: "cancelled", label: "Annulé" },
] as const;

const priorities: Record<
  string,
  { label: string; variant: "neutral" | "blue" | "warning" | "danger" }
> = {
  low: { label: "Basse", variant: "neutral" },
  medium: { label: "Moyenne", variant: "blue" },
  high: { label: "Haute", variant: "warning" },
  urgent: { label: "Urgente", variant: "danger" },
};

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) return err.message;
  return fallback;
}

export default function TasksPage() {
  const [tasks, setTasks] = useState<TaskItem[] | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [selected, setSelected] = useState<TaskItem | null>(null);
  const [comments, setComments] = useState<TaskComment[]>([]);
  const [commentBody, setCommentBody] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState("medium");
  const [assignee, setAssignee] = useState("");
  const [dueDate, setDueDate] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canWrite = useMemo(
    () => ["owner", "admin", "collaborator"].includes(getSession()?.role ?? ""),
    [],
  );

  const load = useCallback(async () => {
    try {
      const data = await api.listTasks();
      setTasks(data.items);
      setSelected((current) =>
        current ? data.items.find((item) => item.id === current.id) ?? null : null,
      );
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les tâches."));
      setTasks([]);
    }
  }, []);

  useEffect(() => {
    void load();
    api.listMembers().then(setMembers).catch(() => setMembers([]));
  }, [load]);

  async function openTask(task: TaskItem) {
    setSelected(task);
    setCommentBody("");
    try {
      setComments(await api.listTaskComments(task.id));
    } catch {
      setComments([]);
    }
  }

  async function createTask(event: React.FormEvent) {
    event.preventDefault();
    if (!title.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api.createTask({
        title: title.trim(),
        description: description.trim() || null,
        priority,
        assignee_id: assignee || null,
        due_date: dueDate || null,
      });
      setTitle("");
      setDescription("");
      setAssignee("");
      setDueDate("");
      setPriority("medium");
      await load();
      setNotice("Tâche créée.");
      await openTask(created);
    } catch (err) {
      setError(messageFor(err, "Création impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function moveTask(task: TaskItem, status: string) {
    setBusy(true);
    setError(null);
    try {
      const updated = await api.updateTask(task.id, { status });
      setTasks((current) =>
        current?.map((item) => (item.id === updated.id ? updated : item)) ?? null,
      );
      setSelected((current) => (current?.id === updated.id ? updated : current));
    } catch (err) {
      setError(messageFor(err, "Mise à jour impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function removeTask(task: TaskItem) {
    if (!window.confirm(`Supprimer « ${task.title} » ?`)) return;
    setBusy(true);
    try {
      await api.deleteTask(task.id);
      setSelected((current) => (current?.id === task.id ? null : current));
      await load();
      setNotice("Tâche supprimée.");
    } catch (err) {
      setError(messageFor(err, "Suppression impossible."));
    } finally {
      setBusy(false);
    }
  }

  async function addComment(event: React.FormEvent) {
    event.preventDefault();
    if (!selected || !commentBody.trim()) return;
    setBusy(true);
    try {
      await api.addTaskComment(selected.id, commentBody.trim());
      setCommentBody("");
      setComments(await api.listTaskComments(selected.id));
      await load();
    } catch (err) {
      setError(messageFor(err, "Commentaire impossible."));
    } finally {
      setBusy(false);
    }
  }

  const memberName = (id: string | null) => {
    if (!id) return "Non assigné";
    const member = members.find((item) => item.user_id === id);
    return member?.full_name || member?.email || "Membre";
  };

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Tâches</h1>
        <p className="mt-1 text-sm text-muted">
          Organisez le travail de l&apos;équipe, suivez les priorités et discutez directement sur
          chaque tâche.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {notice ? <Alert variant="info">{notice}</Alert> : null}

      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle>Nouvelle tâche</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="grid gap-3 md:grid-cols-6" onSubmit={createTask}>
              <div className="md:col-span-2">
                <Label htmlFor="task-title">Titre</Label>
                <Input
                  id="task-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Préparer le comité de direction"
                  maxLength={255}
                  required
                />
              </div>
              <div className="md:col-span-2">
                <Label htmlFor="task-description">Description</Label>
                <Input
                  id="task-description"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Optionnelle"
                />
              </div>
              <div>
                <Label htmlFor="task-priority">Priorité</Label>
                <select
                  id="task-priority"
                  className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                  value={priority}
                  onChange={(e) => setPriority(e.target.value)}
                >
                  {Object.entries(priorities).map(([value, item]) => (
                    <option key={value} value={value}>
                      {item.label}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <Label htmlFor="task-due">Échéance</Label>
                <Input
                  id="task-due"
                  type="date"
                  value={dueDate}
                  onChange={(e) => setDueDate(e.target.value)}
                />
              </div>
              <div className="md:col-span-2">
                <Label htmlFor="task-assignee">Assigné</Label>
                <select
                  id="task-assignee"
                  className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                  value={assignee}
                  onChange={(e) => setAssignee(e.target.value)}
                >
                  <option value="">Non assigné</option>
                  {members.map((member) => (
                    <option key={member.user_id} value={member.user_id}>
                      {member.full_name || member.email}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex items-end md:col-span-4">
                <Button type="submit" disabled={busy}>
                  {busy ? (
                    <Loader2 className="h-4 w-4 animate-spin" />
                  ) : (
                    <Plus className="h-4 w-4" />
                  )}
                  Créer la tâche
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-5">
        {statuses.map((column) => {
          const items = tasks?.filter((task) => task.status === column.value) ?? [];
          return (
            <div key={column.value} className="rounded-xl border border-border bg-surface/50 p-3">
              <div className="mb-2 flex items-center justify-between">
                <p className="text-sm font-semibold">{column.label}</p>
                <Badge variant="neutral">{items.length}</Badge>
              </div>
              <div className="space-y-2">
                {tasks === null ? (
                  <Skeleton className="h-20 w-full" />
                ) : items.length === 0 ? (
                  <p className="rounded-lg border border-dashed border-border p-3 text-xs text-muted">
                    Aucune tâche.
                  </p>
                ) : (
                  items.map((task) => (
                    <article
                      key={task.id}
                      className="cursor-pointer rounded-lg border border-border bg-background p-3 text-sm transition hover:border-blue/40"
                      onClick={() => void openTask(task)}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <p className="font-medium">{task.title}</p>
                        {canWrite ? (
                          <button
                            type="button"
                            className="text-muted hover:text-danger"
                            title="Supprimer"
                            onClick={(event) => {
                              event.stopPropagation();
                              void removeTask(task);
                            }}
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        ) : null}
                      </div>
                      <div className="mt-2 flex flex-wrap items-center gap-1">
                        <Badge variant={priorities[task.priority]?.variant ?? "neutral"}>
                          {priorities[task.priority]?.label ?? task.priority}
                        </Badge>
                        {task.due_date ? (
                          <span className="text-[11px] text-muted">{task.due_date}</span>
                        ) : null}
                      </div>
                      <p className="mt-2 truncate text-xs text-muted">
                        {memberName(task.assignee_id)} · {task.comment_count} commentaire(s)
                      </p>
                      {canWrite ? (
                        <select
                          aria-label={`Statut de ${task.title}`}
                          className="mt-2 h-8 w-full rounded-md border border-border bg-surface px-2 text-xs"
                          value={task.status}
                          onClick={(event) => event.stopPropagation()}
                          onChange={(event) => void moveTask(task, event.target.value)}
                          disabled={busy}
                        >
                          {statuses.map((status) => (
                            <option key={status.value} value={status.value}>
                              {status.label}
                            </option>
                          ))}
                        </select>
                      ) : null}
                    </article>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>

      {selected ? (
        <Card>
          <CardHeader className="flex-row items-start justify-between">
            <div>
              <CardTitle>{selected.title}</CardTitle>
              <p className="mt-1 text-xs text-muted">
                {memberName(selected.assignee_id)} · créée le {formatDate(selected.created_at)}
              </p>
            </div>
            <Button variant="ghost" size="icon" onClick={() => setSelected(null)} title="Fermer">
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-4">
            {selected.description ? (
              <p className="whitespace-pre-wrap text-sm">{selected.description}</p>
            ) : (
              <p className="text-sm text-muted">Aucune description.</p>
            )}
            <div>
              <p className="mb-2 text-sm font-medium">Commentaires</p>
              {comments.length === 0 ? (
                <p className="text-sm text-muted">Aucun commentaire.</p>
              ) : (
                <ul className="space-y-2">
                  {comments.map((comment) => (
                    <li key={comment.id} className="rounded-lg border border-border p-3 text-sm">
                      <p>{comment.body}</p>
                      <p className="mt-1 text-[11px] text-muted">
                        {formatDate(comment.created_at)}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
              {canWrite ? (
                <form className="mt-3 flex gap-2" onSubmit={addComment}>
                  <Input
                    value={commentBody}
                    onChange={(e) => setCommentBody(e.target.value)}
                    placeholder="Ajouter un commentaire"
                    maxLength={4000}
                  />
                  <Button type="submit" disabled={busy || !commentBody.trim()}>
                    Envoyer
                  </Button>
                </form>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
