"use client";

import { useCallback, useEffect, useState } from "react";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { cvApi } from "@/lib/cv-api";
import type { CollaboratorRole, ResumeCollaborator, ShareState } from "@/lib/cv-api";

export type SharePanelProps = {
  resumeId: string;
  onNotice?: (message: string) => void;
};

function shareUrl(token: string): string {
  return `${window.location.origin}/cv/public/${token}`;
}

export function SharePanel({ resumeId, onNotice }: SharePanelProps) {
  const [share, setShare] = useState<ShareState | null>(null);
  const [collaborators, setCollaborators] = useState<ResumeCollaborator[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<CollaboratorRole>("editor");
  const [error, setError] = useState<string | null>(null);

  const notify = useCallback(
    (message: string) => {
      onNotice?.(message);
    },
    [onNotice],
  );

  const load = useCallback(async () => {
    try {
      const [shareState, collaboratorList] = await Promise.all([
        cvApi.getShare(resumeId),
        cvApi.listCollaborators(resumeId),
      ]);
      setShare(shareState);
      setCollaborators(collaboratorList);
      setError(null);
    } catch {
      setError("Impossible de charger le partage.");
    }
  }, [resumeId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function enableShare() {
    try {
      const shareState = await cvApi.enableShare(resumeId);
      setShare(shareState);
      const link = shareUrl(shareState.token as string);
      notify(`Lien de partage : ${link}`);
      if (navigator.clipboard?.writeText) {
        void navigator.clipboard.writeText(link).catch(() => undefined);
      }
    } catch {
      setError("Impossible d'activer le partage.");
    }
  }

  async function revokeShare() {
    try {
      await cvApi.disableShare(resumeId);
      setShare(null);
      notify("Partage désactivé.");
    } catch {
      setError("Impossible de désactiver le partage.");
    }
  }

  async function addCollaborator() {
    const trimmed = email.trim();
    if (!trimmed) return;
    try {
      await cvApi.addCollaborator(resumeId, { email: trimmed, role });
      setEmail("");
      await load();
      notify(`Collaborateur ajouté : ${trimmed}`);
    } catch {
      setError("Impossible d'ajouter le collaborateur.");
    }
  }

  async function removeCollaborator(userId: string) {
    try {
      await cvApi.removeCollaborator(resumeId, userId);
      await load();
    } catch {
      setError("Impossible de retirer le collaborateur.");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Partage</CardTitle>
        <CardDescription>
          Activez le partage public ou invitez des collaborateurs.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        {share ? (
          <div className="space-y-2">
            <p className="text-sm font-medium text-foreground">Lien de partage</p>
            <div className="flex items-center gap-2">
              <input
                readOnly
                value={share.token ? shareUrl(share.token) : ""}
                aria-label="Lien de partage"
                className="flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
              />
              {share.token ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    if (share.token) {
                      void navigator.clipboard?.writeText(shareUrl(share.token as string)).catch(
                        () => undefined,
                      );
                    }
                  }}
                >
                  Copier
                </Button>
              ) : null}
            </div>
            <Button variant="danger" onClick={() => void revokeShare()}>
              Révoquer le partage
            </Button>
          </div>
        ) : (
          <Button onClick={() => void enableShare()}>
            Activer le partage
          </Button>
        )}
        <div className="space-y-2">
          <p className="text-sm font-medium text-foreground">Collaborateurs</p>
          {collaborators.length === 0 ? (
            <p className="text-sm text-muted">Aucun collaborateur.</p>
          ) : (
            <ul className="space-y-2">
              {collaborators.map((collaborator) => (
                <li
                  key={collaborator.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-border p-3"
                >
                  <div className="space-y-0.5">
                    <span className="text-sm font-medium text-foreground">
                      {collaborator.full_name}
                    </span>
                    <span className="text-xs text-muted">{collaborator.email}</span>
                  </div>
                  <Button
                    size="sm"
                    variant="danger"
                    onClick={() => void removeCollaborator(collaborator.user_id)}
                  >
                    Retirer
                  </Button>
                </li>
              ))}
            </ul>
          )}
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Label htmlFor="collaborator-email">Email</Label>
              <Input
                id="collaborator-email"
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </div>
            <div className="w-40">
              <Label htmlFor="collaborator-role">Rôle</Label>
              <select
                id="collaborator-role"
                className="h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
                value={role}
                onChange={(event) => setRole(event.target.value as CollaboratorRole)}
              >
                <option value="editor">editor</option>
                <option value="viewer">viewer</option>
              </select>
            </div>
            <Button onClick={() => void addCollaborator()} disabled={email.trim() === ""}>
              Ajouter
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
