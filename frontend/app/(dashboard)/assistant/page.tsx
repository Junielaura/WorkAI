"use client";

import { Bot, Loader2, MessageSquarePlus, Mic, MicOff, Send, Trash2, Volume2, VolumeX } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Skeleton,
} from "@/components/ui";
import {
  ApiError,
  api,
  type Agent,
  type Conversation,
  type ConversationDetail,
  type UsageSummary,
} from "@/lib/api";
import { getSession } from "@/lib/auth";
import { useVoiceInput } from "@/lib/use-voice";
import { cn, formatDate } from "@/lib/utils";

const defaultTitle = "Nouvelle conversation";

function messageFor(err: unknown, fallback: string): string {
  if (err instanceof ApiError) {
    if (err.status === 403) return "Votre rôle ne permet pas cette action.";
    return err.message;
  }
  return fallback;
}

export default function AssistantPage() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [conversations, setConversations] = useState<Conversation[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<ConversationDetail | null>(null);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [creating, setCreating] = useState(false);
  const [usage, setUsage] = useState<UsageSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);
  const voice = useVoiceInput((text) =>
    setQuestion((current) => (current ? `${current} ${text}` : text)),
  );
  const role = getSession()?.role ?? "";
  const canBilling = ["owner", "admin"].includes(role);

  const loadConversations = useCallback(async () => {
    try {
      const items = await api.listConversations();
      setConversations(items);
      return items;
    } catch (err) {
      setError(messageFor(err, "Impossible de charger les conversations."));
      setConversations([]);
      return [];
    }
  }, []);

  const selectConversation = useCallback(async (conversationId: string) => {
    setSelectedId(conversationId);
    setLoadingDetail(true);
    try {
      const data = await api.getConversation(conversationId);
      setDetail(data);
    } catch (err) {
      setDetail(null);
      setError(messageFor(err, "Impossible de charger la conversation."));
    } finally {
      setLoadingDetail(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    api
      .listAgents()
      .then((items) => {
        if (active) setAgents(items);
      })
      .catch(() => undefined);
    void loadConversations().then((items) => {
      if (active && items.length > 0) {
        void selectConversation(items[0].id);
      }
    });
    if (canBilling) {
      api
        .getUsage()
        .then((summary) => {
          if (active) setUsage(summary);
        })
        .catch(() => undefined);
    }
    return () => {
      active = false;
    };
  }, [canBilling, loadConversations, selectConversation]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [detail?.messages.length, sending]);

  async function createConversation() {
    setCreating(true);
    setError(null);
    try {
      const conversation = await api.createConversation();
      setConversations((prev) => [conversation, ...(prev ?? [])]);
      setSelectedId(conversation.id);
      setDetail({ conversation, messages: [] });
    } catch (err) {
      setError(messageFor(err, "Création de la conversation impossible."));
    } finally {
      setCreating(false);
    }
  }

  async function removeConversation(conversationId: string) {
    if (!window.confirm("Supprimer cette conversation ?")) return;
    try {
      await api.deleteConversation(conversationId);
      setConversations((prev) => (prev ?? []).filter((item) => item.id !== conversationId));
      if (selectedId === conversationId) {
        setSelectedId(null);
        setDetail(null);
      }
    } catch (err) {
      setError(messageFor(err, "Suppression impossible."));
    }
  }

  async function submitQuestion(event: React.FormEvent) {
    event.preventDefault();
    const clean = question.trim();
    if (!clean || sending) return;

    let conversationId = selectedId;
    if (!conversationId) {
      try {
        const conversation = await api.createConversation();
        setConversations((prev) => [conversation, ...(prev ?? [])]);
        setSelectedId(conversation.id);
        setDetail({ conversation, messages: [] });
        conversationId = conversation.id;
      } catch (err) {
        setError(messageFor(err, "Création de la conversation impossible."));
        return;
      }
    }

    setSending(true);
    setError(null);
    setQuestion("");
    try {
      const exchange = await api.sendMessage(conversationId, clean);
      setDetail((prev) =>
        prev
          ? {
              conversation: {
                ...prev.conversation,
                title:
                  prev.conversation.title === defaultTitle
                    ? clean.slice(0, 120)
                    : prev.conversation.title,
              },
              messages: [
                ...prev.messages,
                exchange.user_message,
                exchange.assistant_message,
              ],
            }
          : prev,
      );
      void loadConversations();
      if (canBilling) {
        api.getUsage().then(setUsage).catch(() => undefined);
      }
    } catch (err) {
      setError(messageFor(err, "L'assistant n'a pas pu répondre."));
      setQuestion(clean);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Assistant IA</h1>
          <p className="mt-1 text-sm text-muted">
            Dialoguez avec vos documents indexés. Chaque réponse cite ses sources.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="violet">{agents.length} agents</Badge>
          {usage ? (
            <Badge variant="blue">
              {usage.calls} appels · {usage.total_tokens.toLocaleString("fr-FR")} tokens
            </Badge>
          ) : null}
        </div>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {voice.error ? <Alert variant="danger">{voice.error}</Alert> : null}

      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <Card className="h-fit">
          <CardHeader className="flex-row items-center justify-between gap-2">
            <CardTitle className="text-base">Conversations</CardTitle>
            <Button
              size="sm"
              variant="secondary"
              onClick={createConversation}
              disabled={creating}
              aria-label="Nouvelle conversation"
            >
              {creating ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <MessageSquarePlus className="h-4 w-4" />
              )}
            </Button>
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {conversations === null ? (
              <div className="space-y-2 p-2">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
              </div>
            ) : conversations.length === 0 ? (
              <p className="p-3 text-sm text-muted">
                Aucune conversation. Posez votre première question.
              </p>
            ) : (
              conversations.map((conversation) => (
                <div
                  key={conversation.id}
                  className={cn(
                    "group flex items-center gap-1 rounded-md px-2",
                    selectedId === conversation.id
                      ? "bg-primary/10"
                      : "hover:bg-background/60",
                  )}
                >
                  <button
                    type="button"
                    onClick={() => void selectConversation(conversation.id)}
                    className="min-w-0 flex-1 py-2 text-left"
                  >
                    <p className="truncate text-sm font-medium">{conversation.title}</p>
                    <p className="truncate text-xs text-muted">
                      {formatDate(conversation.updated_at)}
                    </p>
                  </button>
                  <Button
                    variant="ghost"
                    size="icon"
                    className="h-7 w-7 opacity-0 group-hover:opacity-100"
                    onClick={() => void removeConversation(conversation.id)}
                    aria-label="Supprimer la conversation"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="flex min-h-[560px] flex-col">
          <CardHeader className="border-b border-border/70">
            <CardTitle className="flex items-center gap-2 text-base">
              <Bot className="h-4 w-4 text-violet" />
              {detail?.conversation.title ?? "Nouvelle conversation"}
            </CardTitle>
          </CardHeader>

          <CardContent className="flex-1 space-y-4 py-4">
            {loadingDetail ? (
              <div className="space-y-3">
                <Skeleton className="h-16 w-3/4" />
                <Skeleton className="ml-auto h-10 w-1/2" />
                <Skeleton className="h-24 w-4/5" />
              </div>
            ) : !detail || detail.messages.length === 0 ? (
              <div className="rounded-lg border border-dashed border-border p-8 text-center">
                <Bot className="mx-auto h-8 w-8 text-violet" />
                <p className="mt-3 text-sm font-medium">Posez une question sur vos documents</p>
                <p className="mt-1 text-xs text-muted">
                  Les réponses s&apos;appuient uniquement sur les sources indexées. Sans source
                  pertinente, l&apos;assistant s&apos;abstient explicitement.
                </p>
              </div>
            ) : (
              detail.messages.map((message) => (
                <div
                  key={message.id}
                  className={cn(
                    "flex",
                    message.role === "user" ? "justify-end" : "justify-start",
                  )}
                >
                  <div
                    className={cn(
                      "max-w-[85%] space-y-2 rounded-lg px-3 py-2 text-sm",
                      message.role === "user"
                        ? "bg-primary text-white"
                        : "border border-border/70 bg-background/60",
                    )}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>

                    {message.abstained ? (
                      <Badge variant="warning">Abstention honnête</Badge>
                    ) : null}

                    {message.sources && message.sources.length > 0 ? (
                      <div className="space-y-2 border-t border-border/60 pt-2">
                        <p className="text-xs font-medium text-muted">Sources</p>
                        {message.sources.map((source) => (
                          <div
                            key={source.id}
                            className="rounded-md border border-border/60 bg-surface/60 p-2"
                          >
                            <div className="flex flex-wrap items-center gap-1">
                              <Badge variant="teal">{source.document_title}</Badge>
                              {source.page_number ? (
                                <Badge variant="neutral">page {source.page_number}</Badge>
                              ) : null}
                              {source.sheet_name ? (
                                <Badge variant="neutral">feuille {source.sheet_name}</Badge>
                              ) : null}
                              <span className="text-[11px] text-muted">
                                score {source.score.toFixed(2)}
                              </span>
                            </div>
                            <p className="mt-1 line-clamp-3 text-xs text-muted">
                              {source.snippet}
                            </p>
                          </div>
                        ))}
                      </div>
                    ) : null}

                    {message.role === "assistant" && message.provider ? (
                      <p className="text-[11px] text-muted">
                        {message.provider} · {message.model} · {message.latency_ms} ms
                      </p>
                    ) : null}
                    {message.role === "assistant" && voice.synthesisSupported ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="ghost"
                        onClick={() =>
                          voice.speaking ? voice.stopSpeaking() : voice.speak(message.content)
                        }
                        aria-label={voice.speaking ? "Arrêter la lecture vocale" : "Lire la réponse à voix haute"}
                      >
                        {voice.speaking ? <VolumeX className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
                        {voice.speaking ? "Arrêter la lecture" : "Écouter"}
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))
            )}
            <div ref={bottomRef} />
          </CardContent>

          <form
            onSubmit={submitQuestion}
            className="flex items-center gap-2 border-t border-border/70 p-3"
          >
            <label htmlFor="assistant-question" className="sr-only">
              Votre question
            </label>
            <Input
              id="assistant-question"
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              placeholder="Posez une question sur vos documents…"
              autoComplete="off"
            />
            {voice.supported ? (
              <Button
                type="button"
                variant="secondary"
                onClick={voice.toggle}
                disabled={sending}
                title={voice.listening ? "Arrêter la dictée" : "Dicter la question"}
              >
                {voice.listening ? (
                  <MicOff className="h-4 w-4" />
                ) : (
                  <Mic className="h-4 w-4" />
                )}
                <span className="sr-only">
                  {voice.listening ? "Arrêter la dictée" : "Dicter la question"}
                </span>
              </Button>
            ) : null}
            <Button type="submit" disabled={sending || !question.trim()}>
              {sending ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              <span className="sr-only sm:not-sr-only">Envoyer</span>
            </Button>
          </form>
        </Card>
      </div>
    </div>
  );
}
