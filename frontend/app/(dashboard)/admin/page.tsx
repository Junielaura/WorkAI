"use client";

import { CreditCard, ScrollText, ShieldCheck, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge, Card, CardContent, CardHeader, CardTitle } from "@/components/ui";
import { getSession } from "@/lib/auth";

const items = [
  {
    title: "Membres et rôles",
    description: "Invitez des collaborateurs et ajustez leurs permissions.",
    icon: Users,
    href: "/settings",
    available: true,
  },
  {
    title: "Offres et abonnements",
    description: "Configurez les plans, tarifs et quotas facturables.",
    icon: CreditCard,
    href: "#",
    available: false,
  },
  {
    title: "Journal d'audit",
    description: "Consultez les actions sensibles et leur auteur.",
    icon: ShieldCheck,
    href: "#",
    available: false,
  },
  {
    title: "Journaux et factures",
    description: "Exportez les évènements et les factures de l'organisation.",
    icon: ScrollText,
    href: "#",
    available: false,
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
          Pilotez les accès, les offres et la conformité de votre organisation.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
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
        La gestion des offres, de l&apos;audit et de la facturation sera ajoutée dans un lot
        dédié. Les prix et quotas seront administrés en base, jamais codés dans l&apos;interface.
      </p>
    </div>
  );
}
