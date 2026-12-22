"use client";

import { Badge, Button, Progress } from "@/components/ui";
import type { AnalysisCheck, AnalysisResult } from "@/lib/cv-api";

const statusText: Record<AnalysisCheck["status"], string> = {
  pass: "text-success",
  warn: "text-warning",
  fail: "text-danger",
};

const statusLabel: Record<AnalysisCheck["status"], string> = {
  pass: "OK",
  warn: "Attention",
  fail: "Erreur",
};

function scoreTone(score: number): "blue" | "teal" | "danger" {
  if (score >= 80) return "teal";
  if (score >= 50) return "blue";
  return "danger";
}

export type AnalysisResultViewProps = {
  analysis: AnalysisResult;
  onAddMissingSkills?: (skills: string[]) => void;
};

export function AnalysisResultView({ analysis, onAddMissingSkills }: AnalysisResultViewProps) {
  return (
    <div className="space-y-4">
      <div className="space-y-2">
        <p className="text-sm font-medium text-foreground">
          Score ATS : {analysis.ats_score}%
        </p>
        <Progress value={analysis.ats_score} tone={scoreTone(analysis.ats_score)} />
      </div>
      {analysis.job_match_score !== null ? (
        <div className="space-y-2">
          <p className="text-sm font-medium text-foreground">
            Adéquation avec l&apos;offre : {analysis.job_match_score}%
          </p>
          <Progress value={analysis.job_match_score} tone={scoreTone(analysis.job_match_score)} />
        </div>
      ) : null}
      {analysis.keywords ? (
        <div className="space-y-2">
          <p className="text-sm font-medium text-foreground">
            Couverture des mots-clés : {analysis.keywords.coverage}%
          </p>
          <div className="flex flex-wrap gap-2">
            {analysis.keywords.matched.map((word) => (
              <Badge key={word} variant="success">
                {word}
              </Badge>
            ))}
          </div>
          {analysis.keywords.missing.length > 0 ? (
            <>
              <div className="flex flex-wrap gap-2">
                {analysis.keywords.missing.map((word) => (
                  <Badge key={word} variant="warning">
                    {word}
                  </Badge>
                ))}
              </div>
              {onAddMissingSkills ? (
                <Button
                  variant="secondary"
                  onClick={() => onAddMissingSkills(analysis.keywords?.missing ?? [])}
                >
                  Ajouter les mots-clés manquants
                </Button>
              ) : null}
            </>
          ) : null}
        </div>
      ) : null}
      <div className="space-y-2">
        <p className="text-sm font-medium text-foreground">Contrôles</p>
        <ul className="space-y-1">
          {analysis.checks.map((check) => (
            <li key={check.id} className="flex flex-wrap items-baseline gap-2 text-sm">
              <span className={statusText[check.status]}>{statusLabel[check.status]}</span>
              <span className="font-medium text-foreground">{check.label}</span>
              <span className="text-muted">{check.detail}</span>
              {check.suggestion ? <span className="text-muted">Suggestion : {check.suggestion}</span> : null}
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-2">
        <p className="text-sm font-medium text-foreground">Audit</p>
        <div className="space-y-1 text-sm">
          <p>Verbes d&apos;action : {analysis.action_verbs.join(", ") || "Aucun"}</p>
          <p>Verbes faibles : {analysis.weak_verbs.join(", ") || "Aucun"}</p>
          <p>
            Quantifié : {analysis.quantified_count} sur {analysis.word_count} mots (
            {Math.round(analysis.quantified_ratio * 100)}%)
          </p>
          <p>
            Problèmes de dates :{" "}
            {analysis.date_issues.length > 0 ? analysis.date_issues.join(", ") : "Aucun"}
          </p>
          <p>
            Champs manquants :{" "}
            {analysis.missing_fields.length > 0 ? analysis.missing_fields.join(", ") : "Aucun"}
          </p>
          <p>
            Longueur : {analysis.word_count} mots, ~{analysis.page_estimate} page(s)
          </p>
          {analysis.spelling_issues.length > 0 ? (
            <ul className="space-y-1">
              {analysis.spelling_issues.map((issue) => (
                <li key={issue.word}>
                  « {issue.word} » → {issue.suggestion} ({issue.context})
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </div>
      {analysis.top_fixes.length > 0 ? (
        <div className="space-y-1">
          <p className="text-sm font-medium text-foreground">Correctifs prioritaires</p>
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {analysis.top_fixes.map((fix) => (
              <li key={fix}>{fix}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}
