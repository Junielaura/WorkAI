"use client";

import { ArrowLeft, Plus, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { AdminGate } from "@/components/admin/admin-gate";
import { PlanForm } from "@/components/admin/plan-form";
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Skeleton,
} from "@/components/ui";
import { formatAmountCents, planLimitLabel } from "@/lib/admin-helpers";
import {
  ApiError,
  api,
  type AdminPlan,
  type AdminPlanPayload,
  type AdminSubscription,
} from "@/lib/api";

function PlansContent() {
  const [plans, setPlans] = useState<AdminPlan[] | null>(null);
  const [subscription, setSubscription] = useState<AdminSubscription | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [selectedPlanCode, setSelectedPlanCode] = useState("");
  const [assigning, setAssigning] = useState(false);
  const [assignError, setAssignError] = useState<string | null>(null);
  const [assignSuccess, setAssignSuccess] = useState<string | null>(null);
  const [showCreate, setShowCreate] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [actionSuccess, setActionSuccess] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoadError(null);
    try {
      const [planList, current] = await Promise.all([
        api.listAdminPlans(),
        api.getAdminSubscription(),
      ]);
      setPlans(planList);
      setSubscription(current);
      setSelectedPlanCode(current.plan.code);
    } catch (err) {
      setLoadError(
        err instanceof ApiError ? err.message : "Impossible de charger les offres.",
      );
      setPlans((prev) => prev ?? []);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  async function handleAssign() {
    if (!selectedPlanCode) return;
    setAssignError(null);
    setAssignSuccess(null);
    setActionSuccess(null);
    setAssigning(true);
    try {
      const updated = await api.assignAdminSubscription(selectedPlanCode);
      setSubscription(updated);
      setSelectedPlanCode(updated.plan.code);
      setAssignSuccess(
        `Offre « ${updated.plan.name} » affectée à l'organisation. Les limites sont enregistrées dans l'instantané de l'abonnement.`,
      );
      const refreshed = await api.listAdminPlans();
      setPlans(refreshed);
    } catch (err) {
      setAssignError(
        err instanceof ApiError ? err.message : "Affectation de l'offre impossible.",
      );
    } finally {
      setAssigning(false);
    }
  }

  async function handleCreate(payload: AdminPlanPayload) {
    const created = await api.createAdminPlan(payload);
    setShowCreate(false);
    setActionSuccess(`Offre « ${created.name} » créée.`);
    await load();
  }

  async function handleUpdate(planId: string, payload: AdminPlanPayload) {
    const updated = await api.updateAdminPlan(planId, payload);
    setEditingId(null);
    setActionSuccess(
      `Offre « ${updated.name} » mise à jour. Les abonnés existants conservent leur instantané actuel.`,
    );
    await load();
  }

  const subscriptionPlan = subscription?.plan ?? null;
  const snapshotFeatures = subscriptionPlan?.features ?? [];
  const selectablePlans = (plans ?? []).filter(
    (plan) => plan.is_active || plan.code === subscription?.plan.code,
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div>
        <Link
          href="/admin"
          className="inline-flex items-center gap-1 text-xs text-muted hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Administration
        </Link>
        <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              Offres et abonnements
            </h1>
            <p className="mt-1 text-sm text-muted">
              Configurez les plans, leurs quotas et l&apos;offre active de
              l&apos;organisation. Les modifications tarifaires ne s&apos;appliquent
              pas rétroactivement aux abonnements existants.
            </p>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            disabled={plans === null}
            onClick={() => void load()}
          >
            <RefreshCw className="h-3.5 w-3.5" /> Actualiser
          </Button>
        </div>
      </div>

      {loadError ? <Alert variant="danger">{loadError}</Alert> : null}

      <Card>
        <CardHeader>
          <CardTitle>Abonnement de l&apos;organisation</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {plans === null && !subscription ? (
            <Skeleton className="h-32 w-full" />
          ) : subscriptionPlan ? (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-lg font-semibold">{subscriptionPlan.name}</span>
                <Badge variant="blue">{subscriptionPlan.code}</Badge>
                <Badge variant={subscription?.status === "active" ? "success" : "neutral"}>
                  {subscription?.status === "active" ? "Actif" : subscription?.status ?? "—"}
                </Badge>
                <Badge variant="neutral">
                  {formatAmountCents(
                    Math.round(Number(subscriptionPlan.price_monthly) * 100),
                    subscriptionPlan.currency,
                  )}
                  /mois
                </Badge>
                {subscription?.plan_snapshot ? (
                  <Badge variant="neutral">Instantané enregistré</Badge>
                ) : null}
              </div>
              {subscriptionPlan.description ? (
                <p className="text-sm text-muted">{subscriptionPlan.description}</p>
              ) : null}
              {snapshotFeatures.length > 0 ? (
                <ul className="grid gap-2 sm:grid-cols-2">
                  {[...snapshotFeatures]
                    .sort((a, b) => a.sort_order - b.sort_order)
                    .map((feature) => (
                      <li
                        key={feature.key}
                        className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2 text-sm"
                      >
                        <span className="font-medium">{feature.label}</span>
                        <span className="text-xs text-muted">
                          {planLimitLabel(
                            feature.limit_value,
                            feature.unit ?? "unités",
                          )}
                        </span>
                      </li>
                    ))}
                </ul>
              ) : (
                <p className="text-sm text-muted">Aucune fonctionnalité limitée.</p>
              )}

              {assignError ? <Alert variant="danger">{assignError}</Alert> : null}
              {assignSuccess ? <Alert variant="success">{assignSuccess}</Alert> : null}

              <div className="flex flex-col gap-2 border-t border-border pt-4 sm:flex-row sm:items-end">
                <div className="flex-1 space-y-1.5">
                  <label
                    htmlFor="admin-assign-plan"
                    className="text-sm font-medium"
                  >
                    Affecter une offre
                  </label>
                  <select
                    id="admin-assign-plan"
                    className="h-10 w-full rounded-lg border border-border bg-surface px-3 text-sm"
                    value={selectedPlanCode}
                    onChange={(event) => setSelectedPlanCode(event.target.value)}
                  >
                    {selectablePlans.map((plan) => (
                      <option key={plan.id} value={plan.code}>
                        {plan.name} ({plan.code}) —{" "}
                        {formatAmountCents(
                          Math.round(Number(plan.price_monthly) * 100),
                          plan.currency,
                        )}
                        /mois
                      </option>
                    ))}
                  </select>
                </div>
                <Button
                  type="button"
                  disabled={assigning || !selectedPlanCode}
                  onClick={() => void handleAssign()}
                >
                  {assigning ? "Affectation…" : "Affecter à l'organisation"}
                </Button>
              </div>
              <p className="text-xs text-muted">
                L&apos;affectation fige les caractéristiques actuelles de l&apos;offre
                dans l&apos;abonnement de l&apos;organisation. Les organisations
                créées ensuite utiliseront la définition courante des offres.
              </p>
            </>
          ) : (
            <p className="text-sm text-muted">Aucun abonnement actif.</p>
          )}
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">Catalogue des offres</h2>
        <Button
          type="button"
          size="sm"
          onClick={() => {
            setShowCreate((prev) => !prev);
            setEditingId(null);
          }}
        >
          <Plus className="h-4 w-4" /> Nouvelle offre
        </Button>
      </div>

      {actionSuccess ? <Alert variant="success">{actionSuccess}</Alert> : null}

      {showCreate ? (
        <Card>
          <CardHeader>
            <CardTitle>Créer une offre</CardTitle>
          </CardHeader>
          <CardContent>
            <PlanForm
              mode="create"
              onSubmit={handleCreate}
              onCancel={() => setShowCreate(false)}
            />
          </CardContent>
        </Card>
      ) : null}

      {plans === null ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : plans.length === 0 ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted">
            Aucune offre configurée.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {plans.map((plan) => (
            <Card key={plan.id}>
              <CardHeader className="gap-2">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <CardTitle>{plan.name}</CardTitle>
                    <p className="mt-1 font-mono text-xs text-muted">{plan.code}</p>
                  </div>
                  <Badge variant="blue">
                    {formatAmountCents(
                      Math.round(Number(plan.price_monthly) * 100),
                      plan.currency,
                    )}
                    /mois
                  </Badge>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  <Badge variant={plan.is_active ? "success" : "neutral"}>
                    {plan.is_active ? "Active" : "Inactive"}
                  </Badge>
                  <Badge variant={plan.is_public ? "blue" : "neutral"}>
                    {plan.is_public ? "Publique" : "Privée"}
                  </Badge>
                  {plan.is_customized ? (
                    <Badge variant="violet">Personnalisée</Badge>
                  ) : null}
                  <Badge variant="neutral">
                    {plan.subscriber_count} abonné{plan.subscriber_count > 1 ? "s" : ""}
                  </Badge>
                  <Badge variant="neutral">Tri {plan.sort_order}</Badge>
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {plan.description ? (
                  <p className="text-sm text-muted">{plan.description}</p>
                ) : null}
                {plan.features.length === 0 ? (
                  <p className="text-xs text-muted">Aucune fonctionnalité configurée.</p>
                ) : (
                  <ul className="space-y-1.5 text-sm">
                    {[...plan.features]
                      .sort((a, b) => a.sort_order - b.sort_order)
                      .map((feature) => (
                        <li
                          key={feature.key}
                          className="flex items-center justify-between gap-3 rounded-md bg-background px-3 py-1.5"
                        >
                          <span>{feature.label}</span>
                          <span className="text-xs text-muted">
                            {planLimitLabel(
                              feature.limit_value,
                              feature.unit ?? "unités",
                            )}
                          </span>
                        </li>
                      ))}
                  </ul>
                )}
                {editingId === plan.id ? (
                  <div className="border-t border-border pt-4">
                    <PlanForm
                      mode="edit"
                      initial={plan}
                      onSubmit={(payload) => handleUpdate(plan.id, payload)}
                      onCancel={() => setEditingId(null)}
                    />
                  </div>
                ) : (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setEditingId(plan.id);
                      setShowCreate(false);
                      setActionSuccess(null);
                    }}
                  >
                    Modifier l&apos;offre
                  </Button>
                )}
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}

export default function AdminPlansPage() {
  return (
    <AdminGate>
      <PlansContent />
    </AdminGate>
  );
}
