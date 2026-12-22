"use client";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";
import { AnalysisResultView } from "@/components/cv/analysis-result-view";
import type { AnalysisResult } from "@/lib/cv-api";

const textareaClass =
  "w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

export type JobAnalysisPanelProps = {
  jobDescription: string;
  onJobDescriptionChange: (value: string) => void;
  onAnalyze: () => void;
  busy: boolean;
  analysis: AnalysisResult | null;
  onAddMissingSkills?: (skills: string[]) => void;
};

export function JobAnalysisPanel({
  jobDescription,
  onJobDescriptionChange,
  onAnalyze,
  busy,
  analysis,
  onAddMissingSkills,
}: JobAnalysisPanelProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Analyse de l&apos;offre</CardTitle>
        <CardDescription>
          Analysez le CV par rapport à l&apos;offre cible pour détecter les écarts ATS.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1">
          <label htmlFor="job-description" className="text-sm font-medium text-foreground">
            Offre cible
          </label>
          <textarea
            id="job-description"
            className={textareaClass}
            value={jobDescription}
            onChange={(event) => onJobDescriptionChange(event.target.value)}
            placeholder="Collez l'offre d'emploi ici"
          />
        </div>
        <Button onClick={onAnalyze} disabled={busy}>
          {busy ? "Analyse en cours…" : "Analyser l'offre"}
        </Button>
        {busy ? <p className="text-sm text-muted">Analyse en cours…</p> : null}
        {analysis ? (
          <AnalysisResultView
            analysis={analysis}
            onAddMissingSkills={onAddMissingSkills}
          />
        ) : null}
      </CardContent>
    </Card>
  );
}
