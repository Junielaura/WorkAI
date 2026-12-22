"use client";

import { useState } from "react";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { AnalysisResultView } from "@/components/cv/analysis-result-view";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { cvApi, type AnalysisResult, type Resume } from "@/lib/cv-api";

const textareaClass =
  "min-h-40 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground placeholder:text-muted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

export default function CvJobMatchPage() {
  return (
    <CvWorkspacePage
      title="Correspondance avec une offre"
      description="Collez une offre d'emploi pour mesurer l'adéquation du CV courant."
    >
      {(workspace) => (
        <JobMatchContent
          key={workspace.resume!.id}
          resume={workspace.resume!}
          onSaved={workspace.applyResume}
        />
      )}
    </CvWorkspacePage>
  );
}

function JobMatchContent({
  resume,
  onSaved,
}: {
  resume: Resume;
  onSaved: (resume: Resume) => void;
}) {
  const [jobDescription, setJobDescription] = useState(resume.job_description ?? "");
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function saveJobDescription(value: string) {
    if ((resume.job_description ?? "") === value) return;
    const updated = await cvApi.update(resume.id, { job_description: value });
    onSaved(updated);
  }

  async function analyze() {
    if (!jobDescription.trim() || busy) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await cvApi.analyze({
        content: resume.content,
        job_description: jobDescription,
        language: resume.language,
      });
      setAnalysis(result);
      await saveJobDescription(jobDescription);
    } catch (caught) {
      setError(messageFor(caught, "Impossible d'analyser l'offre."));
    } finally {
      setBusy(false);
    }
  }

  async function addMissingSkills(skills: string[]) {
    const existing = new Set(resume.content.skills.map((skill) => skill.name.trim().toLowerCase()));
    const additions = skills
      .map((name) => name.trim())
      .filter((name) => name && !existing.has(name.toLowerCase()))
      .map((name) => ({ name, level: 3, category: "" }));
    if (additions.length === 0) return;
    try {
      const updated = await cvApi.update(resume.id, {
        content: { ...resume.content, skills: [...resume.content.skills, ...additions] },
      });
      onSaved(updated);
      setNotice("Mots-clés manquants ajoutés aux compétences.");
    } catch (caught) {
      setError(messageFor(caught, "Impossible d'ajouter les compétences."));
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Offre cible</CardTitle>
        <CardDescription>
          L&apos;offre est enregistrée avec le CV et utilisée pour l&apos;analyse.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {notice ? <Alert variant="success">{notice}</Alert> : null}
        {error ? <Alert variant="danger">{error}</Alert> : null}
        <div className="space-y-1">
          <label htmlFor="job-match-description" className="text-sm font-medium text-foreground">
            Description de l&apos;offre
          </label>
          <textarea
            id="job-match-description"
            className={textareaClass}
            value={jobDescription}
            onChange={(event) => setJobDescription(event.target.value)}
            placeholder="Collez l'offre d'emploi ici"
          />
        </div>
        <Button onClick={() => void analyze()} disabled={busy || jobDescription.trim() === ""}>
          {busy ? "Analyse en cours…" : "Analyser l'offre"}
        </Button>
        {analysis ? (
          <AnalysisResultView analysis={analysis} onAddMissingSkills={(skills) => void addMissingSkills(skills)} />
        ) : null}
      </CardContent>
    </Card>
  );
}
