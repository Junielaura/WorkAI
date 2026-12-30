"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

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
import {
  paymentReturnFeedback,
  type PaymentReturnFeedback,
} from "@/lib/admin-helpers";
import {
  ApiError,
  api,
  type BillingUsage,
  type CreditPack,
  type CreditTransaction,
  type Member,
  type MeResponse,
  type Organization,
} from "@/lib/api";
import { clearSession, getSession } from "@/lib/auth";
import { formatDate } from "@/lib/utils";

const roleLabels: Record<string, string> = {
  owner: "Propriétaire",
  admin: "Administrateur",
  collaborator: "Collaborateur",
  validator: "Validateur",
  reader: "Lecteur",
};

const invitableRoles = ["collaborator", "validator", "reader"] as const;

export default function SettingsPage() {
  const router = useRouter();
  const [me, setMe] = useState<MeResponse | null>(null);
  const [org, setOrg] = useState<Organization | null>(null);
  const [members, setMembers] = useState<Member[] | null>(null);
  const [membersError, setMembersError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [usage, setUsage] = useState<BillingUsage | null>(null);
  const [packs, setPacks] = useState<CreditPack[] | null>(null);
  const [paymentProvider, setPaymentProvider] = useState<string | null>(null);
  const [transactions, setTransactions] = useState<CreditTransaction[] | null>(null);
  const [purchasing, setPurchasing] = useState<string | null>(null);
  const [billingError, setBillingError] = useState<string | null>(null);
  const [billingSuccess, setBillingSuccess] = useState<string | null>(null);
  const [paymentFeedback, setPaymentFeedback] = useState<PaymentReturnFeedback | null>(
    null,
  );

  const [email, setEmail] = useState("");
  const [role, setRole] = useState<string>("collaborator");
  const [inviteError, setInviteError] = useState<string | null>(null);
  const [inviteSuccess, setInviteSuccess] = useState<string | null>(null);
  const [inviting, setInviting] = useState(false);

  const [editingProfile, setEditingProfile] = useState(false);
  const [profileName, setProfileName] = useState("");
  const [profileEmail, setProfileEmail] = useState("");
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const session = getSession();
  const currentRole = session?.role ?? "";
  const canManage = currentRole === "owner" || currentRole === "admin";
  const canReadMembers = ["owner", "admin", "collaborator"].includes(currentRole);
  const canReadBilling = ["owner", "admin", "collaborator"].includes(currentRole);

  useEffect(() => {
    let active = true;
    Promise.all([api.me(), api.currentOrganization()])
      .then(([profile, organization]) => {
        if (!active) return;
        setMe(profile);
        setOrg(organization);
      })
      .catch(() => {
        if (active) setMembersError("Impossible de charger les informations du compte.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    if (canReadBilling) {
      api
        .getBillingUsage()
        .then((summary) => {
          if (active) setUsage(summary);
        })
        .catch(() => {
          if (active) setUsage(null);
        });
      api
        .getPaymentProvider()
        .then((result) => {
          if (active) setPaymentProvider(result.provider);
        })
        .catch(() => {
          if (active) setPaymentProvider(null);
        });
      api
        .listCreditPacks()
        .then((list) => {
          if (active) setPacks(list);
        })
        .catch(() => {
          if (active) setPacks([]);
        });
      api
        .listCreditTransactions()
        .then((list) => {
          if (active) setTransactions(list);
        })
        .catch(() => {
          if (active) setTransactions([]);
        });
    }

    if (canReadMembers) {
      api
        .listMembers()
        .then((list) => {
          if (active) setMembers(list);
        })
        .catch(() => {
          if (active) setMembersError("Vous n'avez pas accès à la liste des membres.");
        });
    }

    function handleProfileUpdated(event: Event) {
      const updated = (event as CustomEvent<MeResponse | undefined>).detail;
      if (updated) setMe(updated);
    }

    window.addEventListener("sw-profile-updated", handleProfileUpdated);

    return () => {
      active = false;
      window.removeEventListener("sw-profile-updated", handleProfileUpdated);
    };
  }, [canReadBilling, canReadMembers]);

  useEffect(() => {
    const search = window.location.search;
    const params = new URLSearchParams(search);
    const purchase = params.get("purchase");
    if (!purchase) return;
    const reference = params.get("reference");
    if (purchase !== "success" || !reference) {
      setPaymentFeedback(paymentReturnFeedback(search));
      return;
    }
    let active = true;
    api
      .getPayment(reference)
      .then((payment) => {
        if (active) setPaymentFeedback(paymentReturnFeedback(search, payment));
      })
      .catch(() => {
        if (active) setPaymentFeedback(paymentReturnFeedback(search));
      });
    return () => {
      active = false;
    };
  }, []);

  function startProfileEdit() {
    if (!me) return;
    setProfileName(me.user.full_name ?? "");
    setProfileEmail(me.user.email);
    setProfileError(null);
    setProfileSuccess(null);
    setEditingProfile(true);
  }

  async function onSaveProfile(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setProfileError(null);
    setProfileSuccess(null);
    setSavingProfile(true);
    try {
      const updated = await api.updateMe({
        full_name: profileName.trim() || null,
        email: profileEmail.trim(),
      });
      setMe(updated);
      setEditingProfile(false);
      setProfileSuccess("Profil mis à jour.");
      window.dispatchEvent(new CustomEvent("sw-profile-updated", { detail: updated }));
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 409) {
          setProfileError("Cette adresse e-mail est déjà utilisée.");
        } else if (err.status === 422) {
          setProfileError("Veuillez vérifier les informations saisies.");
        } else {
          setProfileError(err.message);
        }
      } else {
        setProfileError("Impossible de mettre à jour le profil.");
      }
    } finally {
      setSavingProfile(false);
    }
  }

  async function handleLogout() {
    setLoggingOut(true);
    const current = getSession();
    try {
      if (current) await api.logout(current.refreshToken);
    } catch {
      /* La session locale doit être fermée même si l'appel réseau échoue. */
    } finally {
      clearSession();
      router.push("/login");
    }
  }

  async function handlePurchasePack(pack: CreditPack) {
    setBillingError(null);
    setBillingSuccess(null);
    setPurchasing(pack.code);
    try {
      const result = await api.purchaseCreditPack(pack.code);
      if (result.checkout_url) {
        window.location.href = result.checkout_url;
        return;
      }
      setUsage((prev) =>
        prev
          ? {
              ...prev,
              credits: {
                ...prev.credits,
                balance: result.balance,
                monthly_balance: result.monthly_balance,
                pack_balance: result.pack_balance,
              },
            }
          : prev,
      );
      setBillingSuccess(`${result.credits_added} crédits ajoutés à votre organisation.`);
      const list = await api.listCreditTransactions();
      setTransactions(list);
    } catch (err) {
      setBillingError(
        err instanceof ApiError
          ? err.message
          : "Achat du pack impossible pour le moment.",
      );
    } finally {
      setPurchasing(null);
    }
  }

  async function onInvite(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setInviteError(null);
    setInviteSuccess(null);
    setInviting(true);
    try {
      const member = await api.addMember(email.trim(), role);
      setMembers((prev) => [...(prev ?? []), member]);
      setInviteSuccess(`${member.email} a rejoint l'organisation.`);
      setEmail("");
      setRole("collaborator");
    } catch (err) {
      if (err instanceof ApiError) {
        setInviteError(
          err.status === 404
            ? "Aucun utilisateur inscrit avec cette adresse e-mail."
            : err.status === 409
              ? "Cet utilisateur est déjà membre de l'organisation."
              : err.message,
        );
      } else {
        setInviteError("Ajout impossible pour le moment.");
      }
    } finally {
      setInviting(false);
    }
  }

  const overQuotaLabels = usage?.over_quota
    ? usage.features
        .filter((feature) => usage.over_quota_features.includes(feature.key))
        .map((feature) => feature.label)
    : [];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Paramètres</h1>
        <p className="mt-1 text-sm text-muted">Votre profil, votre organisation et les accès.</p>
      </div>

      {paymentFeedback ? (
        <Alert variant={paymentFeedback.variant}>{paymentFeedback.message}</Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Profil</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {loading ? (
              <>
                <Skeleton className="h-5 w-40" />
                <Skeleton className="h-5 w-56" />
              </>
            ) : editingProfile ? (
              <form className="space-y-3" onSubmit={onSaveProfile}>
                {profileError ? <Alert variant="danger">{profileError}</Alert> : null}
                <div className="space-y-1.5">
                  <Label htmlFor="profile-full-name">Nom complet</Label>
                  <Input
                    id="profile-full-name"
                    value={profileName}
                    onChange={(event) => setProfileName(event.target.value)}
                    maxLength={255}
                    placeholder="Prénom Nom"
                    autoComplete="name"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="profile-email">E-mail du compte</Label>
                  <Input
                    id="profile-email"
                    type="email"
                    required
                    value={profileEmail}
                    onChange={(event) => setProfileEmail(event.target.value)}
                    placeholder="vous@entreprise.com"
                    autoComplete="email"
                  />
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" size="sm" disabled={savingProfile}>
                    {savingProfile ? "Enregistrement…" : "Enregistrer"}
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={savingProfile}
                    onClick={() => {
                      setEditingProfile(false);
                      setProfileError(null);
                    }}
                  >
                    Annuler
                  </Button>
                </div>
              </form>
            ) : (
              <>
                {profileError ? <Alert variant="danger">{profileError}</Alert> : null}
                {profileSuccess ? <Alert variant="success">{profileSuccess}</Alert> : null}
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Nom</span>
                  <span className="font-medium">{me?.user.full_name ?? "Non renseigné"}</span>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">E-mail</span>
                  <span className="truncate font-medium">{me?.user.email}</span>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Membre depuis</span>
                  <span className="font-medium">
                    {me ? formatDate(me.user.created_at) : "—"}
                  </span>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Rôle dans l&apos;organisation</span>
                  <Badge variant="blue">
                    {roleLabels[currentRole] ?? currentRole ?? "—"}
                  </Badge>
                </div>
                <div className="flex flex-wrap gap-2 border-t border-border pt-3">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={!me}
                    onClick={startProfileEdit}
                  >
                    Modifier le profil
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={loggingOut}
                    onClick={() => void handleLogout()}
                  >
                    {loggingOut ? "Déconnexion…" : "Déconnexion"}
                  </Button>
                </div>
              </>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Organisation</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            {loading ? (
              <>
                <Skeleton className="h-5 w-40" />
                <Skeleton className="h-5 w-56" />
              </>
            ) : (
              <>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Nom</span>
                  <span className="font-medium">{org?.name ?? "—"}</span>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Identifiant</span>
                  <span className="font-mono text-xs">{org?.slug ?? "—"}</span>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Statut</span>
                  <Badge variant="success">{org?.status ?? "—"}</Badge>
                </div>
                <div className="flex justify-between gap-4">
                  <span className="text-muted">Créée le</span>
                  <span className="font-medium">{org ? formatDate(org.created_at) : "—"}</span>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader className="flex-row items-start justify-between gap-3">
          <div>
            <CardTitle>Abonnement et consommation</CardTitle>
            <p className="mt-1 text-xs text-muted">
              Les quotas sont appliqués par l&apos;offre active et suivis par organisation.
            </p>
            {paymentProvider ? (
              <p className="mt-2 text-xs text-muted">
                Paiement : {paymentProvider === "MockProvider" ? "mode simulation" : paymentProvider}
              </p>
            ) : null}
          </div>
          {usage ? <Badge variant="blue">{usage.plan.name}</Badge> : null}
        </CardHeader>
        <CardContent className="space-y-4">
          {!usage ? (
            <p className="text-sm text-muted">Informations de facturation indisponibles.</p>
          ) : (
            <>
              <div className="flex flex-wrap items-center gap-3 text-sm">
                <span className="text-muted">Période : {usage.period}</span>
                <span className="font-medium">{usage.credits.balance} crédits IA restants</span>
                <span className="text-muted">
                  Mensuel : {usage.credits.monthly_balance} · Packs :{" "}
                  {usage.credits.pack_balance}
                </span>
                {usage.credits.period_start ? (
                  <span className="text-muted">
                    Réinitialisé le {formatDate(usage.credits.period_start)}
                  </span>
                ) : null}
              </div>
              {billingError ? <Alert variant="danger">{billingError}</Alert> : null}
              {billingSuccess ? <Alert variant="success">{billingSuccess}</Alert> : null}
              {usage.over_quota ? (
                <Alert variant="warning" title="Quota dépassé">
                  Votre compte dépasse les limites de votre offre
                  {overQuotaLabels.length > 0 ? ` (${overQuotaLabels.join(", ")})` : ""}.
                  La consultation et l&apos;export de vos documents restent disponibles,
                  mais les nouveaux téléversements et créations sont bloqués jusqu&apos;au
                  changement d&apos;offre ou à la libération de l&apos;espace.
                </Alert>
              ) : null}
              <div className="grid gap-3 sm:grid-cols-2">
                {usage.features.map((feature) => {
                  const ratio =
                    feature.limit === null || feature.limit === 0
                      ? 0
                      : Math.min(100, (feature.used / feature.limit) * 100);
                  return (
                    <div key={feature.key} className="rounded-lg border border-border p-3">
                      <div className="flex items-center justify-between gap-2 text-sm">
                        <span className="font-medium">{feature.label}</span>
                        <span className="text-muted">
                          {feature.limit === null
                            ? `${feature.used} / illimité`
                            : `${feature.used} / ${feature.limit}`}
                        </span>
                      </div>
                      {feature.limit !== null ? (
                        <div className="mt-2 h-1.5 rounded-full bg-background">
                          <div
                            className="h-1.5 rounded-full bg-teal"
                            style={{ width: `${Math.max(ratio, 2)}%` }}
                          />
                        </div>
                      ) : null}
                    </div>
                  );
                })}
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-medium">Packs de crédits</h3>
                {packs === null ? (
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Skeleton className="h-24 w-full" />
                    <Skeleton className="h-24 w-full" />
                    <Skeleton className="h-24 w-full" />
                  </div>
                ) : packs.length === 0 ? (
                  <p className="text-sm text-muted">Aucun pack disponible.</p>
                ) : (
                  <div className="grid gap-3 sm:grid-cols-3">
                    {packs.map((pack) => (
                      <div key={pack.code} className="rounded-lg border border-border p-3">
                        <p className="text-sm font-medium">{pack.name}</p>
                        <p className="mt-1 text-xs text-muted">{pack.credits} crédits</p>
                        <p className="mt-2 text-sm font-medium">
                          {pack.price_eur.toFixed(2)} {pack.currency}
                        </p>
                        {canManage ? (
                          <Button
                            className="mt-3 w-full"
                            size="sm"
                            disabled={purchasing !== null}
                            onClick={() => void handlePurchasePack(pack)}
                          >
                            {purchasing === pack.code ? "Achat…" : "Acheter"}
                          </Button>
                        ) : null}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="space-y-2">
                <h3 className="text-sm font-medium">Historique des crédits</h3>
                {transactions === null ? (
                  <Skeleton className="h-16 w-full" />
                ) : transactions.length === 0 ? (
                  <p className="text-sm text-muted">Aucune transaction pour le moment.</p>
                ) : (
                  <ul className="divide-y divide-border rounded-lg border border-border text-sm">
                    {transactions.slice(0, 20).map((transaction) => (
                      <li
                        key={transaction.id}
                        className="flex items-center justify-between gap-3 p-3"
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium">{transaction.reason}</p>
                          <p className="text-xs text-muted">
                            {formatDate(transaction.created_at)}
                            {transaction.balance_after !== null
                              ? ` · solde ${transaction.balance_after}`
                              : ""}
                          </p>
                        </div>
                        <Badge variant={transaction.amount >= 0 ? "success" : "neutral"}>
                          {transaction.amount >= 0 ? "+" : ""}
                          {transaction.amount}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Membres</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {membersError ? <Alert variant="warning">{membersError}</Alert> : null}

          {!canReadMembers ? (
            <p className="text-sm text-muted">
              Votre rôle ne permet pas de consulter la liste des membres.
            </p>
          ) : members === null ? (
            <div className="space-y-2">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : members.length === 0 ? (
            <p className="text-sm text-muted">Aucun membre pour le moment.</p>
          ) : (
            <ul className="divide-y divide-border rounded-lg border border-border">
              {members.map((member) => (
                <li key={member.user_id} className="flex items-center justify-between gap-4 p-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">
                      {member.full_name ?? member.email}
                    </p>
                    <p className="truncate text-xs text-muted">{member.email}</p>
                  </div>
                  <Badge variant={member.role === "owner" ? "violet" : "neutral"}>
                    {roleLabels[member.role] ?? member.role}
                  </Badge>
                </li>
              ))}
            </ul>
          )}

          {canManage ? (
            <form className="space-y-3 rounded-lg border border-border p-4" onSubmit={onInvite}>
              <p className="text-sm font-medium">Ajouter un membre</p>
              <p className="text-xs text-muted">
                L&apos;utilisateur doit déjà posséder un compte SmartWork AI.
              </p>
              {inviteError ? <Alert variant="danger">{inviteError}</Alert> : null}
              {inviteSuccess ? <Alert variant="success">{inviteSuccess}</Alert> : null}
              <div className="grid gap-3 sm:grid-cols-[1fr_auto_auto] sm:items-end">
                <div className="space-y-1.5">
                  <Label htmlFor="member-email">Adresse e-mail</Label>
                  <Input
                    id="member-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="collegue@entreprise.com"
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="member-role">Rôle</Label>
                  <select
                    id="member-role"
                    className="h-10 rounded-lg border border-border bg-surface px-3 text-sm"
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                  >
                    {invitableRoles.map((value) => (
                      <option key={value} value={value}>
                        {roleLabels[value]}
                      </option>
                    ))}
                  </select>
                </div>
                <Button type="submit" disabled={inviting}>
                  {inviting ? "Ajout…" : "Ajouter"}
                </Button>
              </div>
            </form>
          ) : (
            <p className="text-xs text-muted">
              Seuls les propriétaires et administrateurs peuvent ajouter des membres.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
