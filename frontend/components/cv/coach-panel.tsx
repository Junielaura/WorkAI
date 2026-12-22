"use client";

import { useState } from "react";

import { Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { cvApi } from "@/lib/cv-api";
import type { CoachMessage, CvLanguage } from "@/lib/cv-api";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message;
  return fallback;
}

export type CoachPanelProps = {
  resumeId: string;
  jobDescription: string;
  language: CvLanguage;
  onClose?: () => void;
};

export function CoachPanel({
  resumeId,
  jobDescription,
  language,
  onClose,
}: CoachPanelProps) {
  const [messages, setMessages] = useState<CoachMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send() {
    const text = input.trim();
    if (!text || busy) return;
    const nextMessages: CoachMessage[] = [...messages, { role: "user", content: text }];
    setMessages(nextMessages);
    setInput("");
    setBusy(true);
    setError(null);
    try {
      const result = await cvApi.coach({
        messages: nextMessages,
        resume_id: resumeId,
        job_description: jobDescription,
        language,
      });
      setMessages((prev) => [...prev, { role: "assistant", content: result.reply }]);
    } catch (e) {
      setError(messageFor(e, "Erreur lors de l'appel au coach."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Coach IA</CardTitle>
        <CardDescription>
          Posez vos questions sur le CV ou l&apos;offre cible.
        </CardDescription>
        {onClose ? (
          <Button variant="ghost" size="sm" onClick={onClose}>
            Fermer
          </Button>
        ) : null}
      </CardHeader>
      <CardContent className="space-y-3">
        {error ? <p className="text-sm text-danger">{error}</p> : null}
        <div className="space-y-2 max-h-72 overflow-auto">
          {busy ? <p className="text-sm text-muted">Le coach réfléchit…</p> : null}
          {messages.length === 0 && !busy ? (
            <p className="text-sm text-muted">Aucune question posée pour le moment.</p>
          ) : (
            messages.map((message, index) => (
              <div
                key={index}
                className={
                  message.role === "user"
                    ? "flex flex-col items-end"
                    : "flex flex-col items-start"
                }
              >
                <div
                  className={
                    message.role === "user"
                      ? "max-w-[80%] rounded-lg bg-blue px-3 py-2 text-sm text-white"
                      : "max-w-[80%] rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
                  }
                >
                  {message.content}
                </div>
                <span className="text-xs text-muted">
                  {message.role === "user" ? "Vous" : "Coach"}
                </span>
              </div>
            ))
          )}
        </div>
        <div className="flex items-end gap-2">
          <div className="flex-1">
            <Label htmlFor="coach-input">Question</Label>
            <Input
              id="coach-input"
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter") void send();
              }}
            />
          </div>
          <Button onClick={() => void send()} disabled={busy || input.trim() === ""}>
            Envoyer
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}
