"use client";

import { Linkedin } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { cvApi, importLinkedInProfile } from "@/lib/cv-api";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

export default function CvLinkedinPage() {
  return (
    <CvWorkspacePage
      title="Import LinkedIn"
      description="Exportez votre profil LinkedIn en PDF ou connectez votre compte pour récupérer ses informations."
    >
      {() => <LinkedInPanel />}
    </CvWorkspacePage>
  );
}

function LinkedInPanel() {
  const [profileUrl, setProfileUrl] = useState("");
  const [tips, setTips] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleProfileUrl() {
    if (!profileUrl.trim() || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    setTips(null);
    try {
      const result = await importLinkedInProfile(profileUrl.trim());
      setTips(result.instructions);
    } catch (caught) {
      setError(messageFor(caught, "URL LinkedIn invalide."));
    } finally {
      setBusy(false);
    }
  }

  async function handleAuthorize() {
    if (busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await cvApi.linkedinAuthorize();
      if (result.configured && result.authorize_url) {
        window.location.assign(result.authorize_url);
        return;
      }
      setNotice(
        "La connexion OAuth LinkedIn n'est pas configurée. Exportez votre profil en PDF depuis LinkedIn, puis importez ce PDF.",
      );
    } catch (caught) {
      setError(messageFor(caught, "Impossible de démarrer la connexion LinkedIn."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Importer depuis LinkedIn</CardTitle>
        <CardDescription>
          Déposez l&apos;URL de votre profil pour obtenir les instructions d&apos;export, ou
          utilisez la connexion OAuth si elle est disponible.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {notice ? <Alert variant="info">{notice}</Alert> : null}
        {error ? <Alert variant="danger">{error}</Alert> : null}
        {tips ? (
          <Alert variant="info" title="Export LinkedIn requis">
            {tips}
          </Alert>
        ) : (
          <p className="text-xs text-muted">
            LinkedIn ne permet pas l&apos;extraction directe. Exportez votre profil en PDF depuis
            LinkedIn, puis importez ce PDF.
          </p>
        )}
        <div className="space-y-2">
          <Label htmlFor="linkedin-profile-url">URL du profil LinkedIn</Label>
          <div className="flex flex-col gap-2 sm:flex-row">
            <Input
              id="linkedin-profile-url"
              value={profileUrl}
              onChange={(event) => setProfileUrl(event.target.value)}
              placeholder="https://www.linkedin.com/in/votre-profil"
            />
            <Button
              variant="secondary"
              onClick={() => void handleProfileUrl()}
              disabled={busy || profileUrl.trim() === ""}
            >
              {busy ? "Chargement…" : "Continuer"}
            </Button>
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => void handleAuthorize()} disabled={busy}>
            <Linkedin className="h-4 w-4" />
            Importer via OAuth LinkedIn
          </Button>
          <Link
            href="/cv/import"
            className="inline-flex h-10 items-center rounded-lg border border-border px-4 text-sm font-medium text-foreground hover:bg-background"
          >
            Importer un PDF exporté
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
