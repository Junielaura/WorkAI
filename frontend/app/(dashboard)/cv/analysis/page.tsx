"use client";

import { useState } from "react";

import { AnalysisResultView } from "@/components/cv/analysis-result-view";
import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { cvApi, type AnalysisResult } from "@/lib/cv-api";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

export default function CvAnalysisPage() {
  return (
    <CvWorkspacePage
      title="Analyse ATS"
      description="Analysez le CV courant et repérez les points à améliorer pour les logiciels de recrutement."
    >
      {(workspace) => (
        <AnalysisContent
          resume={workspace.resume!}
          onRefresh={() => workspace.refresh()}
        />
      )}
    </CvWorkspacePage>
  );
}

function AnalysisContent({
  resume,
  onRefresh,
}: {
  resume: NonNullable<import("@/lib/cv-api").Resume | null>;
  onRefresh: () => Promise<unknown>;
}) {
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runAnalysis() {
    setBusy(true);
    setError(null);
    try {
      const result = await cvApi.analyze({
        content: resume.content,
        job_description: resume.job_description || undefined,
        language: resume.language,
      });
      setAnalysis(result);
      await onRefresh();
    } catch (caught) {
      setError(messageFor(caught, "Impossible d'analyser le CV."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Analyse du CV « {resume.title} »</CardTitle>
        <CardDescription>
          Le score ATS et les contrôles portent sur le contenu enregistré du CV.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {error ? <Alert variant="danger">{error}</Alert> : null}
        <Button onClick={() => void runAnalysis()} disabled={busy}>
          {busy ? "Analyse en cours…" : analysis ? "Relancer l'analyse ATS" : "Lancer l'analyse ATS"}
        </Button>
        {busy ? <p className="text-sm text-muted">Analyse en cours…</p> : null}
        {analysis ? <AnalysisResultView analysis={analysis} /> : null}
      </CardContent>
    </Card>
  );
}
