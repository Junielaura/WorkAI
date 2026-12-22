"use client";

import { useCallback, useEffect, useState } from "react";

import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { cvApi, type CollaboratorRole, type ResumeCollaborator, type ShareState } from "@/lib/cv-api";

function shareUrl(token: string): string {
  return `${window.location.origin}/cv/public/${token}`;
}

export function PublicSharePanel({
  resumeId,
  onNotice,
}: {
  resumeId: string;
  onNotice?: (message: string) => void;
}) {
  const [share, setShare] = useState<ShareState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setShare(await cvApi.getShare(resumeId));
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
      const state = await cvApi.enableShare(resumeId);
      setShare(state);
      if (state.token) {
        const link = shareUrl(state.token);
        onNotice?.(`Lien de partage : ${link}`);
        void navigator.clipboard?.writeText(link).catch(() => undefined);
      }
    } catch {
      setError("Impossible d'activer le partage.");
    }
  }

  async function revokeShare() {
    try {
      await cvApi.disableShare(resumeId);
      setShare({ enabled: false, token: null });
      onNotice?.("Partage désactivé.");
    } catch {
      setError("Impossible de désactiver le partage.");
    }
  }

  function copyLink() {
    if (!share?.token) return;
    const link = shareUrl(share.token);
    void navigator.clipboard?.writeText(link).catch(() => undefined);
    onNotice?.("Lien de partage copié.");
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Lien de partage public</CardTitle>
        <CardDescription>
          Activez un lien public en lecture seule pour partager le CV courant.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <Alert variant="danger">{error}</Alert> : null}
        {share?.enabled && share.token ? (
          <div className="space-y-3">
            <Label htmlFor="public-share-link">Lien de partage</Label>
            <div className="flex flex-wrap items-center gap-2">
              <input
                id="public-share-link"
                readOnly
                value={shareUrl(share.token)}
                className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
              />
              <Button variant="secondary" onClick={copyLink}>
                Copier
              </Button>
              <a
                href={`/cv/public/${share.token}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-10 items-center rounded-lg border border-border px-4 text-sm font-medium text-foreground hover:bg-background"
              >
                Ouvrir
              </a>
            </div>
            <Button variant="danger" onClick={() => void revokeShare()}>
              Révoquer le partage
            </Button>
          </div>
        ) : (
          <Button onClick={() => void enableShare()}>Activer le partage</Button>
        )}
      </CardContent>
    </Card>
  );
}

export function CollaboratorsPanel({ resumeId }: { resumeId: string }) {
  const [collaborators, setCollaborators] = useState<ResumeCollaborator[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<CollaboratorRole>("editor");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setCollaborators(await cvApi.listCollaborators(resumeId));
      setError(null);
    } catch {
      setError("Impossible de charger les collaborateurs.");
    }
  }, [resumeId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function addCollaborator() {
    const trimmed = email.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await cvApi.addCollaborator(resumeId, { email: trimmed, role });
      setEmail("");
      setNotice(`Collaborateur ajouté : ${trimmed}`);
      await load();
    } catch {
      setError("Impossible d'ajouter le collaborateur.");
    } finally {
      setBusy(false);
    }
  }

  async function removeCollaborator(userId: string) {
    setError(null);
    setNotice(null);
    try {
      await cvApi.removeCollaborator(resumeId, userId);
      setNotice("Collaborateur retiré.");
      await load();
    } catch {
      setError("Impossible de retirer le collaborateur.");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Collaborateurs</CardTitle>
        <CardDescription>
          Invitez des personnes à éditer ou consulter le CV courant.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {notice ? <Alert variant="success">{notice}</Alert> : null}
        {error ? <Alert variant="danger">{error}</Alert> : null}
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-48 flex-1">
            <Label htmlFor="cv-collaborator-email">Email</Label>
            <Input
              id="cv-collaborator-email"
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="collaborateur@example.com"
            />
          </div>
          <div className="w-40">
            <Label htmlFor="cv-collaborator-role">Rôle</Label>
            <select
              id="cv-collaborator-role"
              className="h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
              value={role}
              onChange={(event) => setRole(event.target.value as CollaboratorRole)}
            >
              <option value="editor">editor</option>
              <option value="viewer">viewer</option>
            </select>
          </div>
          <Button
            onClick={() => void addCollaborator()}
            disabled={busy || email.trim() === ""}
          >
            {busy ? "Ajout…" : "Ajouter"}
          </Button>
        </div>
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
                  <span className="text-xs text-muted">
                    {collaborator.email} · {collaborator.role}
                  </span>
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
      </CardContent>
    </Card>
  );
}
