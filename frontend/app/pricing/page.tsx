"use client";

import { Check, Sparkles } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Brand } from "@/components/brand";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import {
  Alert,
  Badge,
  buttonVariants,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Skeleton,
} from "@/components/ui";
import { API_URL } from "@/lib/api";
import { cn } from "@/lib/utils";

type PlanFeature = {
  key: string;
  label: string;
  limit_value: number | null;
  unit: string | null;
};

type PublicPlan = {
  id: string;
  code: string;
  name: string;
  description?: string | null;
  price_monthly: number;
  currency: string;
  features: PlanFeature[];
};

function formatPrice(plan: PublicPlan): string {
  if (plan.price_monthly === 0) return "Gratuit";
  try {
    return new Intl.NumberFormat("fr-FR", {
      style: "currency",
      currency: plan.currency || "EUR",
      maximumFractionDigits: 0,
    }).format(plan.price_monthly);
  } catch {
    return `${plan.price_monthly} ${plan.currency || "EUR"}`;
  }
}

export default function PricingPage() {
  const [plans, setPlans] = useState<PublicPlan[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let active = true;
    fetch(`${API_URL}/api/v1/plans/public`)
      .then(async (response) => {
        if (!response.ok) throw new Error("unavailable");
        const data = (await response.json()) as PublicPlan[];
        if (active) setPlans(data);
      })
      .catch(() => {
        if (active) setUnavailable(true);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b border-border bg-surface/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 lg:px-6">
          <Brand />
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link href="/login" className={cn(buttonVariants({ variant: "ghost" }))}>
              Connexion
            </Link>
            <Link href="/register" className={cn(buttonVariants({ variant: "primary" }))}>
              Commencer
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-14 lg:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <Badge variant="blue" className="mb-4">
            <Sparkles className="h-3.5 w-3.5" />
            Des offres évolutives
          </Badge>
          <h1 className="text-3xl font-semibold tracking-tight sm:text-4xl">
            Choisissez votre rythme
          </h1>
          <p className="mt-3 text-muted">
            Toutes les offres incluent l&apos;isolation de vos données et les permissions côté
            serveur. Les tarifs, quotas et fonctionnalités sont publiés par l&apos;administration
            de la plateforme.
          </p>
        </div>

        {unavailable ? (
          <div className="mx-auto mt-8 max-w-xl">
            <Alert variant="danger" title="Tarification indisponible">
              Impossible de charger les offres publiques. Réessayez dans quelques instants ; vous
              pouvez néanmoins créer un compte gratuitement.
            </Alert>
          </div>
        ) : null}

        {!loading && !unavailable && plans !== null && plans.length === 0 ? (
          <div className="mx-auto mt-8 max-w-xl">
            <Alert variant="info" title="Aucune offre publiée">
              L&apos;administration n&apos;a pas encore publié d&apos;offre. La création de compte
              reste disponible.
            </Alert>
          </div>
        ) : null}

        <div className="mt-10 grid gap-5 lg:grid-cols-3">
          {loading
            ? [0, 1, 2].map((index) => (
                <Card key={index} className="p-6">
                  <Skeleton className="h-5 w-24" />
                  <Skeleton className="mt-3 h-4 w-40" />
                  <Skeleton className="mt-6 h-9 w-32" />
                  <div className="mt-6 space-y-2">
                    <Skeleton className="h-4 w-full" />
                    <Skeleton className="h-4 w-5/6" />
                    <Skeleton className="h-4 w-4/6" />
                  </div>
                </Card>
              ))
            : (plans ?? []).map((plan) => {
                const accent = plan.code === "premium";
                return (
                  <Card
                    key={plan.id}
                    className={cn("relative p-6", accent ? "border-blue/40 shadow-lifted" : "")}
                  >
                    {accent ? (
                      <span className="absolute -top-3 left-6">
                        <Badge variant="blue">Recommandé</Badge>
                      </span>
                    ) : null}
                    <CardHeader className="p-0">
                      <CardTitle>{plan.name}</CardTitle>
                      <p className="text-sm text-muted">{plan.description}</p>
                    </CardHeader>
                    <CardContent className="p-0">
                      <div className="mt-5">
                        <p className="text-3xl font-semibold">
                          {formatPrice(plan)}
                          {plan.price_monthly > 0 ? (
                            <span className="text-sm font-normal text-muted"> / mois</span>
                          ) : null}
                        </p>
                      </div>
                      <ul className="mt-5 space-y-2 text-sm text-muted">
                        {plan.features.map((feature) => (
                          <li key={feature.key} className="flex items-start gap-2">
                            <Check className="mt-0.5 h-4 w-4 shrink-0 text-teal" />
                            <span>{feature.label}</span>
                          </li>
                        ))}
                      </ul>
                      <Link
                        href="/register"
                        className={cn(
                          buttonVariants({ variant: accent ? "primary" : "secondary" }),
                          "mt-6 w-full",
                        )}
                      >
                        {plan.price_monthly === 0
                          ? "Commencer gratuitement"
                          : "Créer un compte"}
                      </Link>
                    </CardContent>
                  </Card>
                );
              })}
        </div>

        <p className="mt-8 text-center text-xs text-muted">
          Les limites d&apos;usage et fonctionnalités détaillées sont définies dans la
          configuration des offres et ne sont jamais codées en dur dans l&apos;interface.
        </p>
      </main>
    </div>
  );
}
