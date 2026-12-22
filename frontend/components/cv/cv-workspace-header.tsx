"use client";

import { Pencil } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import {
  Alert,
  buttonVariants,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/components/ui";
import { useCvWorkspace, type CvWorkspaceState } from "@/hooks/use-cv-workspace";

export type CvWorkspaceHeaderProps = {
  title: string;
  description: string;
  workspace: CvWorkspaceState;
  children?: ReactNode;
};

export function CvWorkspaceHeader({
  title,
  description,
  workspace,
  children,
}: CvWorkspaceHeaderProps) {
  const { summaries, resumeId, selectResume, loading, loadingResume } = workspace;

  return (
    <Card>
      <CardHeader className="gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-foreground">{title}</h1>
          <CardDescription>{description}</CardDescription>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {children}
          <Link
            href={resumeId ? `/cv?resume=${encodeURIComponent(resumeId)}` : "/cv"}
            className={buttonVariants({ variant: "secondary" })}
          >
            <Pencil className="h-4 w-4" />
            Ouvrir dans l&apos;éditeur
          </Link>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="max-w-md space-y-1">
          <label htmlFor="cv-workspace-select" className="text-sm font-medium text-foreground">
            CV courant
          </label>
          <select
            id="cv-workspace-select"
            className="h-10 w-full rounded-lg border border-border bg-surface px-3 py-2 text-sm text-foreground"
            value={resumeId ?? ""}
            disabled={loading || loadingResume || summaries.length === 0}
            onChange={(event) => {
              if (event.target.value) void selectResume(event.target.value);
            }}
          >
            {summaries.length === 0 ? <option value="">Aucun CV</option> : null}
            {summaries.map((summary) => (
              <option key={summary.id} value={summary.id}>
                {summary.title}
              </option>
            ))}
          </select>
        </div>
        {loading || loadingResume ? (
          <p className="text-sm text-muted">Chargement du CV…</p>
        ) : null}
        {workspace.error ? <Alert variant="danger">{workspace.error}</Alert> : null}
      </CardContent>
    </Card>
  );
}

export type CvWorkspacePageProps = {
  title: string;
  description: string;
  children: (workspace: CvWorkspaceState) => ReactNode;
};

export function CvWorkspacePage({ title, description, children }: CvWorkspacePageProps) {
  const workspace = useCvWorkspace();
  return (
    <div className="space-y-6">
      <CvWorkspaceHeader title={title} description={description} workspace={workspace} />
      {workspace.resume ? (
        children(workspace)
      ) : !workspace.loading && !workspace.loadingResume && !workspace.error ? (
        <Alert variant="info" title="Aucun CV pour le moment">
          Créez un CV dans l&apos;éditeur pour utiliser cette page.
        </Alert>
      ) : null}
    </div>
  );
}
