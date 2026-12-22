"use client";

import { BookOpen, Loader2, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Label,
  Skeleton,
} from "@/components/ui";
import { ApiError, api, type KnowledgeArticle } from "@/lib/api";
import { formatDate } from "@/lib/utils";

export default function KnowledgePage() {
  const [articles, setArticles] = useState<KnowledgeArticle[] | null>(null);
  const [query, setQuery] = useState("");
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [tags, setTags] = useState("");
  const [editing, setEditing] = useState<KnowledgeArticle | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (search = "") => {
    try {
      const data = await api.listKnowledge({ q: search || undefined });
      setArticles(data.items);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Chargement impossible.");
      setArticles([]);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  function reset() {
    setEditing(null);
    setTitle("");
    setBody("");
    setTags("");
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const payload = {
        title: title.trim(),
        body: body.trim(),
        tags: tags
          .split(",")
          .map((tag) => tag.trim())
          .filter(Boolean),
        status: editing?.status ?? "draft",
      };
      if (editing) {
        await api.updateKnowledge(editing.id, payload);
      } else {
        await api.createKnowledge(payload);
      }
      reset();
      await load(query);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Enregistrement impossible.");
    } finally {
      setBusy(false);
    }
  }

  async function toggleStatus(article: KnowledgeArticle) {
    setBusy(true);
    try {
      await api.updateKnowledge(article.id, {
        status: article.status === "published" ? "draft" : "published",
      });
      await load(query);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Mise à jour impossible.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(article: KnowledgeArticle) {
    if (!window.confirm(`Supprimer « ${article.title} » ?`)) return;
    setBusy(true);
    try {
      await api.deleteKnowledge(article.id);
      if (editing?.id === article.id) reset();
      await load(query);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Suppression impossible.");
    } finally {
      setBusy(false);
    }
  }

  function edit(article: KnowledgeArticle) {
    setEditing(article);
    setTitle(article.title);
    setBody(article.body);
    setTags(article.tags.join(", "));
  }

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Knowledge Hub</h1>
        <p className="mt-1 text-sm text-muted">
          Capitalisez les procédures et bonnes pratiques de votre organisation, avec recherche et
          publication contrôlée.
        </p>
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}

      <div className="grid gap-6 lg:grid-cols-[1fr_1.6fr]">
        <Card>
          <CardHeader>
            <CardTitle>{editing ? "Modifier l'article" : "Nouvel article"}</CardTitle>
          </CardHeader>
          <CardContent>
            <form className="space-y-3" onSubmit={submit}>
              <div>
                <Label htmlFor="knowledge-title">Titre</Label>
                <Input
                  id="knowledge-title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  required
                />
              </div>
              <div>
                <Label htmlFor="knowledge-body">Contenu</Label>
                <textarea
                  id="knowledge-body"
                  className="min-h-32 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm"
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  required
                />
              </div>
              <div>
                <Label htmlFor="knowledge-tags">Tags (séparés par des virgules)</Label>
                <Input
                  id="knowledge-tags"
                  value={tags}
                  onChange={(e) => setTags(e.target.value)}
                  placeholder="finance, processus"
                />
              </div>
              <div className="flex gap-2">
                <Button type="submit" disabled={busy}>
                  {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
                  {editing ? "Enregistrer" : "Créer"}
                </Button>
                {editing ? (
                  <Button type="button" variant="ghost" onClick={reset}>
                    Annuler
                  </Button>
                ) : null}
              </div>
            </form>
          </CardContent>
        </Card>

        <div className="space-y-3">
          <form
            className="flex gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              void load(query);
            }}
          >
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Rechercher une procédure…"
            />
            <Button type="submit" variant="secondary">
              Rechercher
            </Button>
          </form>

          {articles === null ? (
            <Skeleton className="h-40 w-full" />
          ) : articles.length === 0 ? (
            <Card>
              <CardContent className="flex items-center gap-2 py-8 text-sm text-muted">
                <BookOpen className="h-4 w-4" /> Aucun article trouvé.
              </CardContent>
            </Card>
          ) : (
            articles.map((article) => (
              <Card key={article.id}>
                <CardHeader className="flex flex-row items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <CardTitle>{article.title}</CardTitle>
                      <Badge variant={article.status === "published" ? "success" : "neutral"}>
                        {article.status === "published" ? "Publié" : "Brouillon"}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-muted">
                      Mis à jour le {formatDate(article.updated_at)}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    <Button size="sm" variant="secondary" onClick={() => edit(article)}>
                      Modifier
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => void toggleStatus(article)}
                    >
                      {article.status === "published" ? "Dépublier" : "Publier"}
                    </Button>
                    <Button
                      size="sm"
                      variant="ghost"
                      disabled={busy}
                      onClick={() => void remove(article)}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2">
                  <p className="whitespace-pre-wrap text-sm text-muted">{article.body}</p>
                  {article.tags.length > 0 ? (
                    <div className="flex flex-wrap gap-1">
                      {article.tags.map((tag) => (
                        <Badge key={tag} variant="blue">
                          {tag}
                        </Badge>
                      ))}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
