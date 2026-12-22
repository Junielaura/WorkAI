"use client";

import { useCallback, useEffect, useState } from "react";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { cvApi } from "@/lib/cv-api";
import type { ResumeComment } from "@/lib/cv-api";
import { formatDate } from "@/lib/utils";

export type CommentsPanelSectionOption = {
  key: string;
  label: string;
};

export type CommentsPanelProps = {
  resumeId: string;
  sectionOptions: CommentsPanelSectionOption[];
  currentSection?: string;
};

export function CommentsPanel({ resumeId, sectionOptions, currentSection }: CommentsPanelProps) {
  const [comments, setComments] = useState<ResumeComment[]>([]);
  const [section, setSection] = useState(currentSection ?? sectionOptions[0]?.key ?? "");
  const [body, setBody] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setComments(await cvApi.listComments(resumeId));
      setError(null);
    } catch {
      setError("Impossible de charger les commentaires.");
    }
  }, [resumeId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function submit() {
    const trimmed = body.trim();
    if (!trimmed || !section) return;
    try {
      await cvApi.createComment(resumeId, { section_key: section, body: trimmed });
      setBody("");
      await load();
    } catch {
      setError("Impossible d'ajouter le commentaire.");
    }
  }

  async function toggleResolve(commentId: string, resolved: boolean) {
    try {
      await cvApi.updateComment(commentId, { resolved: !resolved });
      await load();
    } catch {
      setError("Impossible de mettre à jour le commentaire.");
    }
  }

  async function remove(commentId: string) {
    try {
      await cvApi.deleteComment(commentId);
      await load();
    } catch {
      setError("Impossible de supprimer le commentaire.");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Commentaires</CardTitle>
        <CardDescription>Ajoutez des commentaires sur une section du CV.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="space-y-2">
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Label htmlFor="comment-section">Section</Label>
              <select
                id="comment-section"
                className="h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
                value={section}
                onChange={(event) => setSection(event.target.value)}
              >
                {sectionOptions.map((option) => (
                  <option key={option.key} value={option.key}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>
            <div className="flex-1">
              <Label htmlFor="comment-body">Commentaire</Label>
              <Input
                id="comment-body"
                value={body}
                onChange={(event) => setBody(event.target.value)}
                placeholder="Écrivez un commentaire"
              />
            </div>
            <Button onClick={() => void submit()} disabled={body.trim() === "" || !section}>
              Ajouter
            </Button>
          </div>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium text-foreground">Commentaires</p>
          {comments.length === 0 ? (
            <p className="text-sm text-muted">Aucun commentaire.</p>
          ) : (
            <ul className="space-y-2">
              {comments.map((comment) => {
                const sectionLabel =
                  sectionOptions.find((option) => option.key === comment.section_key)?.label ??
                  comment.section_key;
                return (
                  <li key={comment.id} className="rounded-lg border border-border p-3">
                    <div className="flex items-center justify-between gap-2">
                      <div className="space-y-0.5">
                        <span className="text-sm font-medium text-foreground">
                          {comment.author_name}
                        </span>
                        <span className="text-xs text-muted">
                          {sectionLabel} · {formatDate(comment.updated_at ?? comment.created_at)}
                        </span>
                      </div>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => void toggleResolve(comment.id, comment.resolved)}
                        >
                          {comment.resolved ? "Réouvrir" : "Résoudre"}
                        </Button>
                        <Button size="sm" variant="danger" onClick={() => void remove(comment.id)}>
                          Supprimer
                        </Button>
                      </div>
                    </div>
                    <p className="mt-2 text-sm text-foreground">{comment.body}</p>
                    {comment.resolved ? <span className="text-xs text-muted"> Résolu </span> : null}
                  </li>
                );
              })}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
