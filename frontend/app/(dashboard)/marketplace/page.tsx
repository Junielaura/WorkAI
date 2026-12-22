"use client";

import { Loader2, Store } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { ApiError, api, type MarketplaceItem } from "@/lib/api";

export default function MarketplacePage() {
  const [items, setItems] = useState<MarketplaceItem[] | null>(null);
  const [installing, setInstalling] = useState<string | null>(null);
  const [installed, setInstalled] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .listMarketplace()
      .then(setItems)
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Catalogue indisponible.");
        setItems([]);
      });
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

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Marketplace</h1>
        <p className="mt-1 text-sm text-muted">
          Installez des modèles de workflows prêts à l&apos;emploi. Chaque installation crée un
          brouillon que vous pouvez valider avant publication.
        </p>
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
                </CardContent>
              </Card>
            ))}
      </div>
    </div>
  );
}
