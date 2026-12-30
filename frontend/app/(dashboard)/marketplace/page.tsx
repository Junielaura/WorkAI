"use client";

import { Loader2, Send, Store } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Label, Skeleton } from "@/components/ui";
import { ApiError, api, type MarketplaceItem, type MarketplaceListing, type WorkflowItem } from "@/lib/api";
import { getSession } from "@/lib/auth";

export default function MarketplacePage() {
  const [items, setItems] = useState<MarketplaceItem[] | null>(null);
  const [installing, setInstalling] = useState<string | null>(null);
  const [installed, setInstalled] = useState<string[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [ownListings, setOwnListings] = useState<MarketplaceListing[]>([]);
  const [listingName, setListingName] = useState("");
  const [listingDescription, setListingDescription] = useState("");
  const [listingCategory, setListingCategory] = useState("");
  const [workflowId, setWorkflowId] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [platformModerator, setPlatformModerator] = useState(false);
  const [canManage, setCanManage] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const role = getSession()?.role;
    setCanManage(role === "owner" || role === "admin" || role === "collaborator");
    api
      .listMarketplace()
      .then(setItems)
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Catalogue indisponible.");
        setItems([]);
      });
    if (role === "owner" || role === "admin" || role === "collaborator") {
      api.listWorkflows().then(setWorkflows).catch(() => setWorkflows([]));
      api.listOwnMarketplaceListings().then(setOwnListings).catch(() => setOwnListings([]));
    }
    api.me().then((me) => setPlatformModerator(me.user.is_platform_admin || me.user.is_superuser)).catch(() => setPlatformModerator(false));
  }, []);

  async function install(item: MarketplaceItem) {
    setInstalling(item.id);
    setError(null);
    try {
      await api.installMarketplaceItem(item.id);
      setInstalled((current) => [...current, item.id]);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Installation impossible.");
    } finally {
      setInstalling(null);
    }
  }

  async function submitListing(event: React.FormEvent) {
    event.preventDefault();
    const workflow = workflows.find((item) => item.id === workflowId);
    if (!workflow) {
      setError("Choisissez un workflow à proposer.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const listing = await api.createMarketplaceListing({
        name: listingName.trim(),
        description: listingDescription.trim(),
        category: listingCategory.trim(),
        steps: workflow.steps,
      });
      const submitted = await api.submitMarketplaceListing(listing.id);
      setOwnListings((current) => [submitted, ...current]);
      setListingName("");
      setListingDescription("");
      setListingCategory("");
      setWorkflowId("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Soumission impossible.");
      void api.listOwnMarketplaceListings().then(setOwnListings).catch(() => undefined);
    } finally {
      setSubmitting(false);
    }
  }

  async function publishListing(listingId: string) {
    setSubmitting(true);
    setError(null);
    try {
      const published = await api.publishMarketplaceListing(listingId);
      setOwnListings((current) => current.map((item) => item.id === published.id ? published : item));
      setItems(await api.listMarketplace());
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Publication impossible.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Marketplace</h1>
        <p className="mt-1 text-sm text-muted">
          Installez des modèles de workflows prêts à l&apos;emploi. Chaque installation crée un
          brouillon que vous pouvez valider avant publication.
        </p>
        {platformModerator ? (
          <Link href="/admin/marketplace" className="mt-3 inline-flex text-sm font-medium text-blue hover:underline">
            Ouvrir la file de modération
          </Link>
        ) : null}
      </div>

      {error ? <Alert variant="danger">{error}</Alert> : null}
      {installed.length > 0 ? (
        <Alert variant="info">
          {installed.length} modèle(s) installé(s).{" "}
          <Link href="/automations" className="font-medium underline">
            Ouvrir les automatisations
          </Link>
        </Alert>
      ) : null}

      {canManage ? <Card>
        <CardHeader>
          <CardTitle>Proposer un workflow</CardTitle>
          <p className="text-sm text-muted">Les annonces sont vérifiées par un modérateur plateforme avant publication.</p>
        </CardHeader>
        <CardContent>
          {workflows.length === 0 ? (
            <p className="text-sm text-muted">Créez d’abord un workflow dans Automations.</p>
          ) : (
            <form className="grid gap-3 md:grid-cols-2" onSubmit={(event) => void submitListing(event)}>
              <div>
                <Label htmlFor="marketplace-name">Nom de l’annonce</Label>
                <Input id="marketplace-name" value={listingName} onChange={(event) => setListingName(event.target.value)} required maxLength={255} />
              </div>
              <div>
                <Label htmlFor="marketplace-category">Catégorie</Label>
                <Input id="marketplace-category" value={listingCategory} onChange={(event) => setListingCategory(event.target.value)} required maxLength={100} />
              </div>
              <div className="md:col-span-2">
                <Label htmlFor="marketplace-description">Description</Label>
                <textarea id="marketplace-description" className="min-h-20 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm" value={listingDescription} onChange={(event) => setListingDescription(event.target.value)} required maxLength={4000} />
              </div>
              <div>
                <Label htmlFor="marketplace-workflow">Workflow source</Label>
                <select id="marketplace-workflow" className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm" value={workflowId} onChange={(event) => setWorkflowId(event.target.value)} required>
                  <option value="">Choisir un workflow</option>
                  {workflows.map((workflow) => <option key={workflow.id} value={workflow.id}>{workflow.name} · {workflow.status}</option>)}
                </select>
              </div>
              <div className="flex items-end">
                <Button type="submit" disabled={submitting || !workflowId}>
                  {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  Envoyer à la modération
                </Button>
              </div>
            </form>
          )}
          {ownListings.length > 0 ? (
            <div className="mt-5 space-y-2 border-t border-border/70 pt-4">
              <h2 className="text-sm font-medium">Vos annonces</h2>
              {ownListings.map((listing) => (
                <div key={listing.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border/70 p-3 text-sm">
                  <div>
                    <p className="font-medium">{listing.name}</p>
                    {listing.rejection_reason ? <p className="mt-1 text-xs text-danger">Motif : {listing.rejection_reason}</p> : null}
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge variant={listing.status === "published" ? "success" : listing.status === "rejected" ? "danger" : "blue"}>{listing.status}</Badge>
                    {listing.status === "approved" ? (
                      <Button size="sm" disabled={submitting} onClick={() => void publishListing(listing.id)}>Publier</Button>
                    ) : null}
                  </div>
                </div>
              ))}
            </div>
          ) : null}
        </CardContent>
      </Card> : null}

      <div className="grid gap-4 md:grid-cols-3">
        {items === null
          ? [0, 1, 2].map((index) => <Skeleton key={index} className="h-52 w-full" />)
          : items.map((item) => (
              <Card key={item.id}>
                <CardHeader>
                  <Badge variant="blue">{item.category}</Badge>
                  <CardTitle className="mt-2">{item.name}</CardTitle>
                </CardHeader>
                <CardContent className="space-y-3">
                  <p className="text-sm text-muted">{item.description}</p>
                  <p className="text-xs text-muted">{item.steps.length} étape(s)</p>
                  {canManage ? (
                    <Button
                      className="w-full"
                      variant={installed.includes(item.id) ? "secondary" : "primary"}
                      disabled={installing === item.id || installed.includes(item.id)}
                      onClick={() => void install(item)}
                    >
                      {installing === item.id ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Store className="h-4 w-4" />
                      )}
                      {installed.includes(item.id) ? "Installé" : "Installer"}
                    </Button>
                  ) : null}
                </CardContent>
              </Card>
            ))}
      </div>
    </div>
  );
}
