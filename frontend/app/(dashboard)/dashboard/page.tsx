"use client";

import { ArrowRight, BarChart3, Building2, ClipboardList, FileText, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { api, type Member, type MeResponse, type Organization } from "@/lib/api";
import { getSession } from "@/lib/auth";

const roleLabels: Record<string, string> = {
  owner: "Propriétaire",
  admin: "Administrateur",
  collaborator: "Collaborateur",
  validator: "Validateur",
  reader: "Lecteur",
};

export default function DashboardPage() {
  const [me, setMe] = useState<MeResponse | null>(null);
  const [org, setOrg] = useState<Organization | null>(null);
  const [members, setMembers] = useState<Member[] | null>(null);
  const [documentCount, setDocumentCount] = useState<number | null>(null);
  const [dashboardCount, setDashboardCount] = useState<number | null>(null);
  const [reportCount, setReportCount] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const session = getSession();
    if (!session) return;
    let active = true;
    Promise.all([
      api.me(),
      api.currentOrganization(),
      api.listDocuments({ limit: 1 }),
      api.listDashboards(),
      api.listReports(),
    ])
      .then(([profile, organization, documents, dashboards, reports]) => {
        if (!active) return;
        setMe(profile);
        setOrg(organization);
        setDocumentCount(documents.total);
        setDashboardCount(dashboards.length);
        setReportCount(reports.length);
      })
      .catch(() => {
        if (active) setError("Certaines informations n'ont pas pu être chargées.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    api
      .listMembers()
      .then((memberList) => {
        if (active) setMembers(memberList);
      })
      .catch(() => {
        if (active) setMembers([]);
      });
    return () => {
      active = false;
    };
  }, []);

  const firstName = (me?.user.full_name ?? "").trim().split(/\s+/)[0];
  const role = getSession()?.role;

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          {firstName ? `Bonjour, ${firstName}` : "Vue d'ensemble"}
        </h1>
        <p className="mt-1 text-sm text-muted">
          Voici l&apos;état de votre espace de travail {org ? `« ${org.name} »` : ""}.
        </p>
      </div>

      {error ? (
        <div className="rounded-lg border border-warning/30 bg-warning/10 p-3 text-sm">{error}</div>
      ) : null}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-sm font-medium text-muted">Organisation</CardTitle>
            <Building2 className="h-4 w-4 text-blue" />
          </CardHeader>
          <CardContent>
            {loading ? (
              <Skeleton className="h-7 w-32" />
            ) : (
              <>
                <p className="text-lg font-semibold">{org?.name ?? "—"}</p>
                <p className="mt-1 text-xs text-muted">
                  Statut : {org?.status ?? "—"} · {role ? roleLabels[role] ?? role : "—"}
                </p>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-sm font-medium text-muted">Membres</CardTitle>
            <Users className="h-4 w-4 text-violet" />
          </CardHeader>
          <CardContent>
            {loading ? (
              <Skeleton className="h-7 w-16" />
            ) : (
              <>
                <p className="text-lg font-semibold">{members?.length ?? 0}</p>
                <Link
                  href="/settings"
                  className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue hover:underline"
                >
                  Gérer les accès <ArrowRight className="h-3 w-3" />
                </Link>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-sm font-medium text-muted">Documents</CardTitle>
            <FileText className="h-4 w-4 text-teal" />
          </CardHeader>
          <CardContent>
            {documentCount === null ? (
              <Skeleton className="h-7 w-16" />
            ) : (
              <>
                <p className="text-lg font-semibold">{documentCount}</p>
                <Link
                  href="/documents"
                  className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue hover:underline"
                >
                  Ouvrir la bibliothèque <ArrowRight className="h-3 w-3" />
                </Link>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-sm font-medium text-muted">Tableaux de bord</CardTitle>
            <BarChart3 className="h-4 w-4 text-violet" />
          </CardHeader>
          <CardContent>
            {dashboardCount === null ? (
              <Skeleton className="h-7 w-16" />
            ) : (
              <>
                <p className="text-lg font-semibold">{dashboardCount}</p>
                <Link
                  href="/dashboards"
                  className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue hover:underline"
                >
                  Voir les analyses <ArrowRight className="h-3 w-3" />
                </Link>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="text-sm font-medium text-muted">Rapports</CardTitle>
            <ClipboardList className="h-4 w-4 text-blue" />
          </CardHeader>
          <CardContent>
            {reportCount === null ? (
              <Skeleton className="h-7 w-16" />
            ) : (
              <>
                <p className="text-lg font-semibold">{reportCount}</p>
                <Link
                  href="/reports"
                  className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-blue hover:underline"
                >
                  Consulter les rapports <ArrowRight className="h-3 w-3" />
                </Link>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Premiers pas</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <Step done title="Créer votre organisation" description="Votre espace multi-tenant est actif." />
          <Step
            done
            title="Sécuriser votre compte"
            description="Authentification JWT avec rotation des jetons de rafraîchissement."
          />
          <Step
            title="Inviter des collaborateurs"
            description="Attribuez des rôles adaptés (collaborateur, validateur, lecteur)."
            href="/settings"
            cta="Ouvrir les paramètres"
          />
          <Step
            done={(documentCount ?? 0) > 0}
            title="Importer vos premiers documents"
            description="Ingestion PDF, DOCX, XLSX et CSV avec OCR, classification et recherche sourcée."
            href="/documents"
            cta="Importer"
          />
          <Step
            done={(dashboardCount ?? 0) > 0}
            title="Créer un tableau de bord"
            description="Suivez vos KPI et visualisez leur évolution dans le temps."
            href="/dashboards"
            cta="Créer"
          />
          <Step
            done={(reportCount ?? 0) > 0}
            title="Programmer un rapport"
            description="Automatisez des rapports vérifiés, exportables en DOCX, PDF et XLSX."
            href="/reports"
            cta="Programmer"
          />
        </CardContent>
      </Card>

      <p className="text-xs text-muted">
        Cette interface n&apos;affiche aucune donnée fictive. Les compteurs sont issus de votre
        organisation et les étapes se mettent à jour automatiquement.
      </p>
    </div>
  );
}

function Step({
  title,
  description,
  done = false,
  href,
  cta,
}: {
  title: string;
  description: string;
  done?: boolean;
  href?: string;
  cta?: string;
}) {
  return (
    <div className="flex items-start gap-3 rounded-lg border border-border p-3">
      <span
        className={
          done
            ? "mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-success/15 text-success"
            : "mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full border border-border text-muted"
        }
        aria-hidden="true"
      >
        {done ? "✓" : ""}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium">{title}</p>
        <p className="text-xs text-muted">{description}</p>
      </div>
      {href && cta ? (
        <Link href={href} className="shrink-0 text-xs font-medium text-blue hover:underline">
          {cta}
        </Link>
      ) : null}
    </div>
  );
}
