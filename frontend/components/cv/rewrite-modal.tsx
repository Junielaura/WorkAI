"use client";

import { useEffect, useState } from "react";

import {
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui";
import { applyRewriteSelection, diffLines } from "@/lib/cv-editor-helpers";
import type { ResumeContent, RewriteResult } from "@/lib/cv-api";
import { richTextToPlainText } from "@/lib/rich-text";
import { cn } from "@/lib/utils";

export type RewriteModalProps = {
  originalContent: ResumeContent;
  result: RewriteResult | null;
  busy: boolean;
  onClose: () => void;
  onApply: (content: ResumeContent) => void;
};

function ChangeDiff({ before, after }: { before: string; after: string }) {
  return (
    <div className="space-y-1 rounded-lg border border-border bg-background/40 p-3 text-sm">
      {diffLines(richTextToPlainText(before), richTextToPlainText(after)).map((part, index) => (
        <div
          key={index}
          className={cn(
            part.type === "same" && "whitespace-pre-wrap text-foreground",
            part.type === "removed" && "whitespace-pre-wrap text-danger",
            part.type === "added" && "whitespace-pre-wrap text-success",
          )}
        >
          {part.text || " "}
        </div>
      ))}
    </div>
  );
}

export function RewriteModal({
  originalContent,
  result,
  busy,
  onClose,
  onApply,
}: RewriteModalProps) {
  const [rejected, setRejected] = useState<Set<string>>(new Set());

  useEffect(() => {
    setRejected(new Set());
  }, [result]);

  const selectedFields = result
    ? result.changes
        .filter((change) => !rejected.has(change.field))
        .map((change) => change.field)
    : [];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Réécriture IA"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <Card className="max-h-[80vh] w-full max-w-lg overflow-auto">
        <CardHeader>
          <CardTitle>Réécriture IA</CardTitle>
          <CardDescription>
            {result
              ? "Cochez les modifications à conserver, puis appliquez la sélection."
              : "Aucune proposition de réécriture n'est disponible."}
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {!result ? (
            <Button variant="secondary" onClick={onClose}>
              Fermer
            </Button>
          ) : (
            <>
              {result.warnings && result.warnings.length > 0 ? (
                <ul className="list-disc space-y-1 pl-5 text-sm text-warning">
                  {result.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              ) : null}
              <div className="space-y-3">
                {result.changes.map((change) => (
                  <div key={change.field} className="rounded-lg border border-border p-3">
                    <div className="flex items-center gap-3">
                      <input
                        id={`rewrite-change-${change.field}`}
                        type="checkbox"
                        checked={!rejected.has(change.field)}
                        onChange={() =>
                          setRejected((prev) => {
                            const next = new Set(prev);
                            if (next.has(change.field)) {
                              next.delete(change.field);
                            } else {
                              next.add(change.field);
                            }
                            return next;
                          })
                        }
                      />
                      <label
                        htmlFor={`rewrite-change-${change.field}`}
                        className="text-sm font-medium text-foreground"
                      >
                        {change.label}
                      </label>
                      <span className="text-xs text-muted">{change.field}</span>
                    </div>
                    <ChangeDiff before={change.before} after={change.after} />
                  </div>
                ))}
              </div>
              <Button
                onClick={() =>
                  onApply(applyRewriteSelection(originalContent, result.content, selectedFields))
                }
                disabled={busy || selectedFields.length === 0}
              >
                Appliquer la sélection
              </Button>
            </>
          )}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              Ignorer
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
