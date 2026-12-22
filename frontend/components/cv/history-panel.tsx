"use client";

import { useCallback, useEffect, useState } from "react";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { cvApi } from "@/lib/cv-api";
import type { Resume, ResumeDraft, ResumeVersionSummary } from "@/lib/cv-api";
import { formatDate } from "@/lib/utils";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  return fallback;
}

export type HistoryPanelProps = {
  resumeId: string;
  current: ResumeDraft;
  onRestore: (resume: Resume) => void;
};

export function HistoryPanel({ resumeId, current, onRestore }: HistoryPanelProps) {
  const [versions, setVersions] = useState<ResumeVersionSummary[]>([]);
  const [label, setLabel] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      setVersions(await cvApi.listVersions(resumeId));
      setError(null);
    } catch (e) {
      setError(messageFor(e, "Impossible de charger les versions."));
    }
  }, [resumeId]);

  useEffect(() => {
    void load();
  }, [load]);

  async function createVersion() {
    const trimmed = label.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setError(null);
    try {
      await cvApi.createVersion(resumeId, trimmed);
      setLabel("");
      await load();
      setNotice(`Version « ${trimmed} » créée.`);
    } catch (e) {
      setError(messageFor(e, "Impossible de créer la version."));
    } finally {
      setBusy(false);
    }
  }

  async function restore(versionId: string) {
    try {
      const resume = await cvApi.restoreVersion(resumeId, versionId);
      onRestore(resume);
      setNotice("Version restaurée.");
    } catch (e) {
      setError(messageFor(e, "Impossible de restaurer la version."));
    }
  }

  async function remove(versionId: string) {
    try {
      await cvApi.deleteVersion(resumeId, versionId);
      await load();
    } catch (e) {
      setError(messageFor(e, "Impossible de supprimer la version."));
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Historique</CardTitle>
        <CardDescription>
          Version actuelle : {current.title}
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {notice ? <p className="text-sm text-success">{notice}</p> : null}
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <Label htmlFor="version-label">Libellé</Label>
            <Input
              id="version-label"
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="Ex. Version initiale"
            />
          </div>
          <Button onClick={() => void createVersion()} disabled={busy || label.trim() === ""}>
            Créer une version
          </Button>
        </div>
        <div className="space-y-2">
          <p className="text-sm font-medium text-foreground">Versions</p>
          {versions.length === 0 ? (
            <p className="text-sm text-muted">Aucune version enregistrée.</p>
          ) : (
            <ul className="space-y-2">
              {versions.map((version) => (
                <li
                  key={version.id}
                  className="flex items-center justify-between gap-2 rounded-lg border border-border p-3"
                >
                  <div className="space-y-0.5">
                    <span className="text-sm font-medium text-foreground">{version.label}</span>
                    <span className="text-xs text-muted">{formatDate(version.created_at)}</span>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" variant="secondary" onClick={() => void restore(version.id)}>
                      Restaurer
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => void remove(version.id)}>
                      Supprimer
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
