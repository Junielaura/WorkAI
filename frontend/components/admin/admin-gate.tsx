"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Card, CardContent, CardHeader, CardTitle, Skeleton } from "@/components/ui";
import { adminRoleCanAccess } from "@/lib/admin-helpers";
import { getSession } from "@/lib/auth";

export function AdminGate({ children }: { children: React.ReactNode }) {
  const [role, setRole] = useState<string | null>(null);

  useEffect(() => {
    setRole(getSession()?.role ?? "");
  }, []);

  if (role === null) {
    return (
      <div className="mx-auto max-w-4xl space-y-4">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  if (!adminRoleCanAccess(role)) {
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
            <Link
              href="/admin"
              className="mt-3 inline-flex text-sm font-medium text-blue hover:underline"
            >
              Retour à l&apos;administration
            </Link>
          </CardContent>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
}
