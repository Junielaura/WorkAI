"use client";

import { CreditCard, ScrollText, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui";
import { getSession } from "@/lib/auth";

const memberItem = {
  title: "Membres et rôles",
  description: "Ajoutez des comptes existants et gérez leurs rôles.",
  icon: Users,
  href: "/settings",
};

const items = [
  {
    title: "Offres et abonnements",
    description: "Gérez les offres et consultez l’abonnement de l’organisation.",
    icon: CreditCard,
    href: "/admin/plans",
    available: true,
  },
  {
    title: "Journal d'audit",
    description: "Filtrez et exportez les actions sensibles de l’organisation.",
    icon: ShieldCheck,
    href: "/admin/audit",
    available: true,
  },
  {
    title: "Factures",
    description: "Consultez et exportez les factures enregistrées.",
    icon: ScrollText,
    href: "/admin/invoices",
    available: true,
  },
];

export default function AdminPage() {
  const [role, setRole] = useState<string | null>(null);

  useEffect(() => {
    setRole(getSession()?.role ?? null);
  }, []);

  const canAccess = role === "owner" || role === "admin";

  if (role && !canAccess) {
    return (
      <div className="mx-auto max-w-2xl">
        <Card>
          <CardHeader>
            <CardTitle>Accès restreint</CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-sm text-muted">
              Cette section est réservée aux propriétaires et administrateurs de
              l&apos;organisation.
            </p>
            <Link href="/dashboard" className="mt-3 inline-flex text-sm font-medium text-blue hover:underline">
              Retour à la vue d&apos;ensemble
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <div className="flex items-center gap-2">
          <h1 className="text-2xl font-semibold tracking-tight">Administration</h1>
          <Badge variant="violet">Owner / Admin</Badge>
        </div>
        <p className="mt-1 text-sm text-muted">
          Gérez les offres, les journaux d’audit et les factures de l’organisation.
        </p>
      </div>

      <Link href={memberItem.href} className="flex items-center gap-3 rounded-xl border border-border bg-surface p-4 transition hover:border-blue/40 hover:shadow-lifted focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue">
        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-lg bg-background">
          <Users className="h-5 w-5 text-blue" />
        </span>
        <span>
          <span className="block font-medium">{memberItem.title}</span>
          <span className="mt-1 block text-sm text-muted">{memberItem.description}</span>
        </span>
      </Link>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {items.map((item) => {
          const Icon = item.icon;
          const content = (
            <Card className={item.available ? "transition hover:shadow-lifted" : "opacity-80"}>
              <CardHeader className="flex-row items-start justify-between">
                <span className="grid h-10 w-10 place-items-center rounded-lg bg-background">
                  <Icon className="h-5 w-5 text-blue" />
                </span>
                {item.available ? (
                  <Badge variant="success">Disponible</Badge>
                ) : (
                  <Badge variant="neutral">Bientôt</Badge>
                )}
              </CardHeader>
              <CardContent>
                <p className="font-medium">{item.title}</p>
                <p className="mt-1 text-sm text-muted">{item.description}</p>
              </CardContent>
            </Card>
          );
          return item.available ? (
            <Link key={item.title} href={item.href} className="block">
              {content}
            </Link>
          ) : (
            <div key={item.title} aria-disabled="true">
              {content}
            </div>
          );
        })}
      </div>

      <p className="text-xs text-muted">
        Les offres, quotas, évènements d&apos;audit et factures sont administrés en base
        et via les API d&apos;administration de votre organisation.
      </p>
    </div>
  );
}
