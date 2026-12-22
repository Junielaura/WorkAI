"use client";

import { Bell, FileUser, Menu, Search, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useState } from "react";

import { Brand } from "@/components/brand";
import { ProfileMenu } from "@/components/layout/profile-menu";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge, Button, Skeleton } from "@/components/ui";
import { api, type MeResponse, type Organization } from "@/lib/api";
import {
  clearSession,
  getSession,
  setActiveOrganization,
  type Session,
} from "@/lib/auth";
import { accountNav, workspaceNav, type NavItem } from "@/lib/nav";
import { cn } from "@/lib/utils";

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [session, setSessionState] = useState<Session | null>(null);
  const [ready, setReady] = useState(false);
  const [me, setMe] = useState<MeResponse | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    const current = getSession();
    if (!current) {
      router.replace("/login");
      return;
    }
    setSessionState(current);
    setReady(true);
    Promise.all([api.me(), api.listOrganizations()])
      .then(([profile, organizations]) => {
        setMe(profile);
        setOrgs(organizations);
      })
      .catch(() => setError("Impossible de charger votre espace de travail."));
  }, [router]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    const refreshProfile = (event: Event) => {
      const updated = (event as CustomEvent<MeResponse | undefined>).detail;
      if (updated) {
        setMe(updated);
        return;
      }
      api.me().then(setMe).catch(() => {
        /* keep the last known profile if refresh fails */
      });
    };
    window.addEventListener("sw-profile-updated", refreshProfile);
    return () => window.removeEventListener("sw-profile-updated", refreshProfile);
  }, []);

  const role = session?.role ?? me?.memberships.find(
    (m) => m.organization_id === session?.organizationId,
  )?.role;

  const canAdmin = role === "owner" || role === "admin";

  const accountItems = useMemo(
    () => accountNav.filter((item) => item.href !== "/admin" || canAdmin),
    [canAdmin],
  );

  const activeOrgName =
    orgs.find((org) => org.id === session?.organizationId)?.name ??
    me?.memberships.find((m) => m.organization_id === session?.organizationId)
      ?.organization_name ??
    "Mon organisation";

  const handleOrgChange = useCallback((orgId: string) => {
    const role = me?.memberships.find((m) => m.organization_id === orgId)?.role ?? "reader";
    setActiveOrganization(orgId, role);
    window.location.reload();
  }, [me]);

  const handleLogout = useCallback(async () => {
    setLoggingOut(true);
    const current = getSession();
    try {
      if (current) await api.logout(current.refreshToken);
    } catch {
      /* ignore network errors on logout */
    } finally {
      clearSession();
      setLoggingOut(false);
      router.push("/login");
    }
  }, [router]);

  const handleProfileUpdated = useCallback((profile: MeResponse) => {
    setMe(profile);
    window.dispatchEvent(new CustomEvent("sw-profile-updated", { detail: profile }));
  }, []);

  if (!ready) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background">
        <div className="w-full max-w-md space-y-3 p-6">
          <Skeleton className="h-8 w-40" />
          <Skeleton className="h-24 w-full" />
          <Skeleton className="h-24 w-full" />
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-background">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-surface focus:px-3 focus:py-2 focus:text-sm"
      >
        Aller au contenu principal
      </a>

      {mobileOpen ? (
        <button
          aria-label="Fermer la navigation"
          className="fixed inset-0 z-30 bg-black/40 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      ) : null}

      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-64 shrink-0 flex-col border-r border-border bg-surface transition-transform lg:static lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0",
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-border px-5">
          <Brand href="/dashboard" />
          <button
            className="rounded-md p-1 text-muted hover:bg-background lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Fermer le menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-5" aria-label="Navigation principale">
          <NavSection items={workspaceNav} pathname={pathname} />
          <NavSection items={accountItems} pathname={pathname} />
        </nav>

        <div className="border-t border-border p-3">
          <div className="rounded-lg bg-background p-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wide text-muted">Offre</span>
              <Badge variant="blue">Free</Badge>
            </div>
            <p className="mt-2 text-xs text-muted">
              Passez à Premium pour débloquer les agents IA et les automatisations.
            </p>
            <Link
              href="/pricing"
              className="mt-2 inline-flex text-xs font-medium text-blue hover:underline"
            >
              Voir les offres
            </Link>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-border bg-surface/90 px-4 backdrop-blur lg:px-6">
          <button
            className="rounded-md p-2 text-muted hover:bg-background lg:hidden"
            onClick={() => setMobileOpen(true)}
            aria-label="Ouvrir le menu"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div className="hidden min-w-0 flex-1 items-center gap-2 md:flex">
            <Search className="h-4 w-4 shrink-0 text-muted" />
            <input
              type="search"
              placeholder="Recherche globale (bientôt disponible)"
              disabled
              className="h-9 w-full max-w-sm rounded-lg border border-border bg-background px-3 text-sm text-muted placeholder:text-muted disabled:cursor-not-allowed"
              aria-label="Recherche globale"
            />
          </div>

          <div className="ml-auto flex items-center gap-2">
            <label className="sr-only" htmlFor="org-switcher">
              Organisation active
            </label>
            <select
              id="org-switcher"
              className="h-9 max-w-[12rem] rounded-lg border border-border bg-surface px-2 text-sm text-foreground"
              value={session?.organizationId ?? ""}
              onChange={(event) => handleOrgChange(event.target.value)}
            >
              {orgs.length === 0 ? (
                <option value={session?.organizationId ?? ""}>{activeOrgName}</option>
              ) : (
                orgs.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name}
                  </option>
                ))
              )}
            </select>

            <Button variant="ghost" size="icon" disabled title="Notifications (bientôt)">
              <Bell className="h-4 w-4" />
            </Button>
            <ThemeToggle />

            <div className="border-l border-border pl-2">
              <ProfileMenu
                me={me}
                onUpdated={handleProfileUpdated}
                onLogout={handleLogout}
                loggingOut={loggingOut}
              />
            </div>
          </div>
        </header>

        <main id="main-content" className="flex-1 px-4 py-6 lg:px-8 lg:py-8">
          {error ? (
            <div className="mb-4 rounded-lg border border-danger/30 bg-danger/10 p-3 text-sm">
              {error}
            </div>
          ) : null}
          {children}
        </main>
      </div>
    </div>
  );
}
function NavSection({ items, pathname }: { items: NavItem[]; pathname: string }) {
  const [opened, setOpened] = useState<Record<string, boolean>>({});

  return (
    <div className="space-y-1">
      {items.map((item) => {
        const Icon = item.icon ?? FileUser;
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        const hasSubmenu = !!item.submenu?.length;
        const isSubmenuOpen = opened[item.href] === true;

        if (item.soon) {
          return (
            <div
              key={item.href}
              className="flex cursor-not-allowed items-center gap-2 rounded-lg px-3 py-2 text-sm text-muted/70"
              title="Disponible dans un prochain lot"
            >
              <Icon className="h-4 w-4" />
              <span className="truncate">{item.label}</span>
              <Badge variant="neutral" className="ml-auto text-[10px]">
                bientôt
              </Badge>
            </div>
          );
        }

        const itemClass = cn(
          "flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors",
          active ? "bg-blue/10 font-medium text-blue" : "text-foreground hover:bg-background",
        );

        return (
          <div
            key={item.href}
            className={cn(
              "flex flex-col",
              hasSubmenu ? "relative" : "items-center gap-2",
            )}
          >
            {hasSubmenu ? (
              <button
                type="button"
                className={itemClass}
                aria-expanded={isSubmenuOpen}
                aria-controls={`submenu-${item.href.replace(/\W/g, "-")}`}
                onClick={() =>
                  setOpened((prev) => {
                    const next: Record<string, boolean> = {};
                    for (const key of Object.keys(prev)) next[key] = false;
                    next[item.href] = !prev[item.href];
                    return next;
                  })
                }
              >
                <Icon className="h-4 w-4" />
                <span className="truncate">{item.label}</span>
              </button>
            ) : (
              <Link href={item.href} className={itemClass}>
                <Icon className="h-4 w-4" />
                <span className="truncate">{item.label}</span>
              </Link>
            )}

            {hasSubmenu ? (
              <div
                id={`submenu-${item.href.replace(/\W/g, "-")}`}
                className={cn(
                  "absolute left-24 top-0 z-30 w-48 rounded-lg bg-white py-1 pl-1 text-sm text-muted shadow-sm ring-offset-background transition-opacity duration-200",
                  isSubmenuOpen
                    ? "visible opacity-100"
                    : "invisible pointer-events-none opacity-0",
                )}
              >
                {item.submenu?.map((sub) => {
                  const subActive =
                    pathname === sub.href || pathname.startsWith(`${sub.href}/`);
                  return (
                    <Link
                      key={sub.href}
                      href={sub.href}
                      onClick={() => setOpened({})}
                      className={cn(
                        "block rounded-md px-2 py-1.5 text-sm transition-colors",
                        subActive ? "bg-blue/10 text-blue" : "hover:bg-background",
                      )}
                    >
                      <span className="truncate">{sub.label}</span>
                    </Link>
                  );
                })}
              </div>
            ) : null}
          </div>
        );
      })}
    </div>
  );
}
