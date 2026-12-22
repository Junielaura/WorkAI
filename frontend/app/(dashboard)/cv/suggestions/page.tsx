"use client";

import { useState } from "react";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { RewriteModal } from "@/components/cv/rewrite-modal";
import { SuggestionDiffModal } from "@/components/cv/suggestion-diff-modal";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { richTextToPlainText } from "@/lib/rich-text";
import {
  cvApi,
  type AiSuggestResult,
  type Resume,
  type ResumeContent,
  type RewriteResult,
} from "@/lib/cv-api";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

export default function CvSuggestionsPage() {
  return (
    <CvWorkspacePage
      title="Suggestions IA"
      description="Obtenez des propositions de réécriture et des suggestions pour améliorer le CV courant."
    >
      {(workspace) => (
        <SuggestionsContent
          key={workspace.resume!.id}
          resume={workspace.resume!}
          onSaved={workspace.applyResume}
        />
      )}
    </CvWorkspacePage>
  );
}

function SuggestionsContent({
  resume,
  onSaved,
}: {
  resume: Resume;
  onSaved: (resume: Resume) => void;
}) {
  const [rewriteBusy, setRewriteBusy] = useState(false);
  const [rewriteResult, setRewriteResult] = useState<RewriteResult | null>(null);
  const [suggestBusy, setSuggestBusy] = useState(false);
  const [suggestion, setSuggestion] = useState<AiSuggestResult | null>(null);
  const [applyBusy, setApplyBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function requestRewrite() {
    setRewriteBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await cvApi.rewrite(resume.id, {
        job_description: resume.job_description || undefined,
      });
      setRewriteResult(result);
    } catch (caught) {
      setError(messageFor(caught, "La réécriture est impossible."));
    } finally {
      setRewriteBusy(false);
    }
  }

  async function applyRewrite(content: ResumeContent) {
    setApplyBusy(true);
    setError(null);
    try {
      await cvApi.createVersion(resume.id, "Avant réécriture").catch(() => undefined);
      const updated = await cvApi.update(resume.id, { content });
      onSaved(updated);
      setRewriteResult(null);
      setNotice("Réécriture appliquée au CV.");
    } catch (caught) {
      setError(messageFor(caught, "Impossible d'appliquer la réécriture."));
    } finally {
      setApplyBusy(false);
    }
  }

  async function requestSuggestion() {
    setSuggestBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await cvApi.suggestAi({
        kind: "summary",
        language: resume.language,
        current_text: richTextToPlainText(resume.content.summary),
        resume_id: resume.id,
      });
      setSuggestion(result);
    } catch (caught) {
      setError(messageFor(caught, "Le service d'IA est momentanément indisponible."));
    } finally {
      setSuggestBusy(false);
    }
  }

  async function applySuggestion(text: string) {
    setApplyBusy(true);
    setError(null);
    try {
      const updated = await cvApi.update(resume.id, {
        content: { ...resume.content, summary: text },
      });
      onSaved(updated);
      setSuggestion(null);
      setNotice("Suggestion appliquée au profil du CV.");
    } catch (caught) {
      setError(messageFor(caught, "Impossible d'appliquer la suggestion."));
    } finally {
      setApplyBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Améliorer « {resume.title} »</CardTitle>
          <CardDescription>
            Relisez chaque proposition avant de l&apos;appliquer au CV.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {notice ? <Alert variant="success">{notice}</Alert> : null}
          {error ? <Alert variant="danger">{error}</Alert> : null}
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void requestRewrite()} disabled={rewriteBusy}>
              {rewriteBusy ? "Réécriture en cours…" : "Réécrire avec l'IA"}
            </Button>
            <Button variant="secondary" onClick={() => void requestSuggestion()} disabled={suggestBusy}>
              {suggestBusy ? "Génération en cours…" : "Suggérer un profil"}
            </Button>
          </div>
          <p className="text-sm text-muted">
            La réécriture propose des changements section par section. La suggestion de profil
            propose une nouvelle accroche.
          </p>
        </CardContent>
      </Card>

      {rewriteResult ? (
        <RewriteModal
          originalContent={resume.content}
          result={rewriteResult}
          busy={applyBusy}
          onClose={() => setRewriteResult(null)}
          onApply={(content) => void applyRewrite(content)}
        />
      ) : null}
      {suggestion ? (
        <SuggestionDiffModal
          original={richTextToPlainText(resume.content.summary)}
          suggestion={suggestion}
          onApply={(text) => void applySuggestion(text)}
          onClose={() => setSuggestion(null)}
        />
      ) : null}
    </div>
  );
}
