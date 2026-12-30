"use client";

import { useState } from "react";
import { cn } from "@/lib/utils";

import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";
import { diffLines } from "@/lib/cv-editor-helpers";
import type { AiSuggestResult } from "@/lib/cv-api";
import { richTextToPlainText } from "@/lib/rich-text";
import { buildExperiencePatch } from "@/lib/cv-editor-helpers";

export type SuggestionDiffModalProps = {
  original: string;
  suggestion: AiSuggestResult;
  busyVariants?: boolean;
  onRequestVariants?: () => void;
  onApply: (text: string) => void;
  onClose: () => void;
  onRegenerate?: () => void;
  onApplyExperience?: (patch: { description?: string; achievements?: string[] } | null) => void;
};

function DiffLines({ before, after }: { before: string; after: string }) {
  return (
    <div className="space-y-1 rounded-lg border border-border bg-background/40 p-3 text-sm">
      {diffLines(before, after).map((part, index) => (
        <div
          key={index}
          className={cn(
            part.type === "same" && "whitespace-pre-wrap text-foreground",
            part.type === "removed" && "whitespace-pre-wrap text-danger",
            part.type === "added" && "whitespace-pre-wrap text-success",
          )}
        >
          {part.text || " "}
        </div>
      ))}
    </div>
  );
}

export function SuggestionDiffModal({
  original,
  suggestion,
  busyVariants = false,
  onRequestVariants,
  onApply,
  onClose,
  onRegenerate,
  onApplyExperience,
}: SuggestionDiffModalProps) {
  const variants = suggestion.variants ?? [];
  const [variantIndex, setVariantIndex] = useState(0);
  const displayText =
    variants.length > 0 ? variants[Math.min(variantIndex, variants.length - 1)] : suggestion.text;
  const plainOriginal = richTextToPlainText(original);
  const plainDisplayText = richTextToPlainText(displayText);

  const experiencePatch = buildExperiencePatch(suggestion.description, suggestion.achievements);
  const hasExperienceToApply = experiencePatch !== null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Suggestion IA"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <Card className="max-h-[80vh] w-full max-w-lg overflow-auto">
        <CardHeader>
          <CardTitle>Suggestion IA</CardTitle>
          <CardDescription>
            Modifications proposées par l&apos;IA. Choisissez d&apos;appliquer ou d&apos;ignorer.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {suggestion.warnings && suggestion.warnings.length > 0 ? (
            <ul className="list-disc space-y-1 pl-5 text-sm text-warning">
              {suggestion.warnings.map((warning) => (
                <li key={warning}>{warning}</li>
              ))}
            </ul>
          ) : null}
          {variants.length > 0 ? (
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Variantes</p>
              <div className="flex flex-wrap gap-2">
                {variants.map((variant, index) => (
                  <Button
                    key={variant}
                    variant={index === variantIndex ? "primary" : "secondary"}
                    onClick={() => setVariantIndex(index)}
                  >
                    {index + 1}
                  </Button>
                ))}
              </div>
              {busyVariants ? (
                <p className="text-sm text-muted">Génération des variantes en cours…</p>
              ) : null}
              {onRequestVariants ? (
                <Button variant="ghost" onClick={onRequestVariants}>
                  Générer d&apos;autres variantes
                </Button>
              ) : null}
            </div>
          ) : null}
          <div className="space-y-1 text-sm font-medium text-foreground">Différence</div>
          <DiffLines before={plainOriginal} after={plainDisplayText} />
          {suggestion.description !== undefined || suggestion.achievements !== undefined ? (
            <div className="space-y-2">
              <p className="text-sm font-medium text-foreground">Proposition d&apos;expérience</p>
              {suggestion.description !== undefined ? (
                <div className="whitespace-pre-wrap rounded-lg border border-border bg-background/40 p-3 text-sm text-foreground">
                  {richTextToPlainText(suggestion.description)}
                </div>
              ) : null}
              {suggestion.achievements !== undefined ? (
                <ul className="list-disc space-y-1 pl-5 text-sm">
                  {suggestion.achievements.map((achievement) => (
                    <li key={achievement}>{achievement}</li>
                  ))}
                </ul>
              ) : null}
              {onApplyExperience && hasExperienceToApply ? (
                <Button onClick={() => onApplyExperience(experiencePatch)}>
                  Utiliser l&apos;expérience
                </Button>
              ) : null}
              {onApplyExperience && !hasExperienceToApply ? (
                <p className="text-sm text-muted capitalize">
                  Aucune expérience à appliquer pour cette variante
                </p>
              ) : null}
            </div>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              Ignorer
            </Button>
            {onRegenerate ? (
              <Button variant="ghost" onClick={onRegenerate}>
                Régénérer
              </Button>
            ) : null}
            <Button onClick={() => onApply(displayText)}>Utiliser</Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
