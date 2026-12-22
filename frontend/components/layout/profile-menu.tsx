"use client";

import { ChevronDown, LogOut, Pencil, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Alert, Button, Input, Label } from "@/components/ui";
import { ApiError, api, type MeResponse } from "@/lib/api";
import { cn, formatDate, initials } from "@/lib/utils";

type ProfileMenuProps = {
  me: MeResponse | null;
  onUpdated: (profile: MeResponse) => void;
  onLogout: () => Promise<void>;
  loggingOut: boolean;
};

export function ProfileMenu({
  me,
  onUpdated,
  onLogout,
  loggingOut,
}: ProfileMenuProps) {
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handlePointerDown(event: MouseEvent) {
      if (!menuRef.current?.contains(event.target as Node)) {
        setOpen(false);
        setEditing(false);
        setError(null);
        setSuccess(null);
      }
    }

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        setEditing(false);
        setError(null);
        setSuccess(null);
      }
    }

    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  function closeMenu() {
    setOpen(false);
    setEditing(false);
    setError(null);
    setSuccess(null);
  }

  function startEditing() {
    if (!me) return;
    setFullName(me.user.full_name ?? "");
    setEmail(me.user.email);
    setError(null);
    setSuccess(null);
    setEditing(true);
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);
    setSaving(true);
    try {
      const updated = await api.updateMe({
        full_name: fullName.trim() || null,
        email: email.trim(),
      });
      onUpdated(updated);
      setEditing(false);
      setSuccess("Profil mis à jour.");
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.status === 409) {
          setError("Cette adresse e-mail est déjà utilisée.");
        } else if (err.status === 422) {
          setError("Veuillez vérifier les informations saisies.");
        } else {
          setError(err.message);
        }
      } else {
        setError("Impossible de mettre à jour le profil.");
      }
    } finally {
      setSaving(false);
    }
  }

  const displayName = me?.user.full_name ?? "Utilisateur";
  const displayEmail = me?.user.email ?? "";
  const avatarInitials = initials(displayName || "SW");

  return (
    <div className="relative" ref={menuRef}>
      <button
        type="button"
        className={cn(
          "flex items-center gap-2 rounded-lg p-1 text-left transition-colors hover:bg-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue",
          open && "bg-background",
        )}
        onClick={() => {
          if (open) closeMenu();
          else {
            setOpen(true);
            setError(null);
            setSuccess(null);
          }
        }}
        aria-label="Ouvrir le menu du profil"
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="header-profile-dialog"
      >
        <span
          className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-violet/15 text-xs font-semibold text-violet"
          aria-hidden="true"
        >
          {avatarInitials}
        </span>
        <span className="hidden min-w-0 flex-col leading-tight sm:flex">
          <span className="max-w-[10rem] truncate text-sm font-medium">{displayName}</span>
          <span className="max-w-[10rem] truncate text-xs text-muted">{displayEmail}</span>
        </span>
        <ChevronDown className="hidden h-4 w-4 shrink-0 text-muted md:block" aria-hidden="true" />
      </button>

      {open ? (
        <div
          id="header-profile-dialog"
          role="dialog"
          aria-labelledby="header-profile-title"
          className="absolute right-0 top-full z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] rounded-xl border border-border bg-surface p-4 text-sm shadow-lg"
        >
          <div className="flex items-center justify-between gap-3">
            <h2 id="header-profile-title" className="font-semibold">
              Profil utilisateur
            </h2>
            <button
              type="button"
              className="rounded-md p-1 text-muted hover:bg-background hover:text-foreground"
              onClick={closeMenu}
              aria-label="Fermer le menu du profil"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {editing ? (
            <form className="mt-4 space-y-3" onSubmit={handleSubmit}>
              {error ? <Alert variant="danger">{error}</Alert> : null}
              <div className="space-y-1.5">
                <Label htmlFor="header-profile-full-name">Nom complet</Label>
                <Input
                  id="header-profile-full-name"
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  maxLength={255}
                  placeholder="Prénom Nom"
                  autoComplete="name"
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="header-profile-email">E-mail du compte</Label>
                <Input
                  id="header-profile-email"
                  type="email"
                  required
                  value={email}
                  onChange={(event) => setEmail(event.target.value)}
                  placeholder="vous@entreprise.com"
                  autoComplete="email"
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button type="submit" size="sm" disabled={saving}>
                  {saving ? "Enregistrement…" : "Enregistrer"}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={saving}
                  onClick={() => {
                    setEditing(false);
                    setError(null);
                  }}
                >
                  Annuler
                </Button>
              </div>
            </form>
          ) : (
            <>
              {success ? (
                <div className="mt-3">
                  <Alert variant="success">{success}</Alert>
                </div>
              ) : null}
              <dl className="mt-4 space-y-3">
                <div>
                  <dt className="text-xs text-muted">Nom complet</dt>
                  <dd className="font-medium">{me?.user.full_name ?? "Non renseigné"}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">E-mail du compte</dt>
                  <dd className="truncate font-medium">{me?.user.email ?? "Chargement…"}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">Membre depuis</dt>
                  <dd className="font-medium">
                    {me ? formatDate(me.user.created_at) : "—"}
                  </dd>
                </div>
              </dl>
              <div className="mt-4 flex flex-wrap gap-2 border-t border-border pt-3">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={!me}
                  onClick={startEditing}
                >
                  <Pencil className="h-3.5 w-3.5" />
                  Modifier le profil
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={loggingOut}
                  onClick={() => {
                    closeMenu();
                    void onLogout();
                  }}
                >
                  <LogOut className="h-3.5 w-3.5" />
                  {loggingOut ? "Déconnexion…" : "Déconnexion"}
                </Button>
              </div>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
