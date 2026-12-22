# Sous-menus « Mon CV » fonctionnels — Plan d'implémentation

> **Pour l'agent exécutant :** suivre ce plan tâche par tâche. Chaque étape est TDD : écrire le test qui échoue, vérifier l'échec, implémenter, vérifier le succès. Ne pas committer sans demande explicite de l'utilisateur.

**Objectif :** transformer les 9 entrées du sous-menu « Mon CV » en pages réelles sous `/cv/*`, avec une sélection de CV persistante, un en-tête commun, des panneaux extraits de l'éditeur existant, sans changer le rendu ni le comportement de `/cv` (création, édition, import, historique, partage, commentaires, coach).

**Architecture :** un hook client `useCvWorkspace` (liste des CV, CV sélectionné, draft, messages) et un composant `CvWorkspaceHeader` partagés par les pages outils. Les logiques pures (résolution du CV sélectionné, options de commentaires, draft/summary) vivent dans `lib/cv-workspace.ts`. Les gros morceaux de `/cv` (assistant d'import, import LinkedIn, résultats d'analyse ATS, panneau de partage) sont extraits en composants réutilisables avec un rendu strictement identique.

**Tech Stack :** Next.js App Router (client components), React, TypeScript, Tailwind, composants `components/ui/*`, `cvApi` (`lib/cv-api.ts`), helpers `lib/cv-templates.ts`, Vitest (`tests/**/*.test.ts`, alias `@`, environnement `node`), Playwright E2E avec routes mockées.

**Source de la spec :** `docs/superpowers/specs/2026-12-17-cv-submenu-pages-design.md`

---

## Contraintes globales

- Aucun changement backend / aucune nouvelle route API : utiliser exclusivement `cvApi` et les types existants.
- Aucune régression de `/cv` : le rendu de l'éditeur, la carte Import, le panneau LinkedIn, le partage et les collaborateurs doivent rester identiques.
- Routes existantes conservées : `/cv`, `/cv/public/[token]`, `/cv/linkedin/callback`.
- Sélection du CV : `?resume=<id>` d'abord, sinon `localStorage["cv-last-resume"]`, sinon le CV le plus récent renvoyé par `cvApi.list()`. Persister le choix dans `localStorage`.
- Toutes les pages outils sont des Client Components (`"use client"`) et gèrent : chargement (`Skeleton`), erreur (`Alert variant="destructive"`), liste vide, aucun CV sélectionné.
- Pas de mutation d'objets/tableaux (spread, `map`, `filter`).
- Pas de `console.log`.
- UI en français, libellés cohérents avec `/cv` et la spec.
- Pas de `localStorage` hors `useEffect`/événements côté client (éviter les erreurs SSR/hydratation).
- Le dépôt Git est à la racine `/home/laura` ; les fichiers `WorkAI/frontend` ne sont pas suivis actuellement. Ne pas committer.
- Commandes depuis `/home/laura/WorkAI/frontend` : tests unitaires `npx vitest run <fichier>`, typecheck `npx tsc --noEmit`, lint `npm run lint`, E2E `npx playwright test e2e/cv-tools.spec.ts` (ou ciblé avec `-g`).

---

## Carte des fichiers

| Fichier | Action | Rôle |
|---|---|---|
| `frontend/lib/cv-workspace.ts` | Créer | Helpers purs : clé localStorage, résolution du CV, draft/summary, options de commentaires |
| `frontend/tests/cv-workspace.test.ts` | Créer | Tests unitaires des helpers purs |
| `frontend/components/layout/app-shell.tsx` | Modifier | Corriger `NavSection` (état React au lieu de `useRef`) |
| `frontend/lib/use-cv-workspace.ts` | Créer | Hook client partagé des pages outils |
| `frontend/components/cv/workspace-header.tsx` | Créer | En-tête commun + sélecteur de CV + états chargement/erreur/vide |
| `frontend/components/cv/public-share-panel.tsx` | Créer | Carte « Lien public » extraite de `SharePanel` |
| `frontend/components/cv/collaborators-panel.tsx` | Créer | Carte « Collaborateurs » extraite de `SharePanel` |
| `frontend/components/cv/share-panel.tsx` | Modifier | Recomposer les deux panneaux à l'identique |
| `frontend/components/cv/job-analysis-panel.tsx` | Modifier | Exporter `AnalysisResultView` |
| `frontend/components/cv/import-panel.tsx` | Créer | `CvImportWizard` + `LinkedInImportPanel` extraits de `/cv` |
| `frontend/app/(dashboard)/cv/analysis/page.tsx` | Créer | Analyse ATS du CV |
| `frontend/app/(dashboard)/cv/job-match/page.tsx` | Créer | Matching CV vs offre |
| `frontend/app/(dashboard)/cv/suggestions/page.tsx` | Créer | Suggestions IA (profil / description / réalisations) |
| `frontend/app/(dashboard)/cv/history/page.tsx` | Créer | Historique des versions |
| `frontend/app/(dashboard)/cv/comments/page.tsx` | Créer | Commentaires par section |
| `frontend/app/(dashboard)/cv/share/page.tsx` | Créer | Lien public |
| `frontend/app/(dashboard)/cv/collaborators/page.tsx` | Créer | Collaborateurs |
| `frontend/app/(dashboard)/cv/import/page.tsx` | Créer | Import de CV (fichier / collage) |
| `frontend/app/(dashboard)/cv/linkedin/page.tsx` | Créer | Import LinkedIn |
| `frontend/app/(dashboard)/cv/page.tsx` | Modifier | Utiliser les composants extraits (mêmes props/classes) |
| `frontend/e2e/cv-tools.spec.ts` | Créer | E2E des sous-pages, navigation, persistance et non-régression `/cv` |
| `docs/USER_GUIDE.md` | Modifier | Documenter les 9 sous-pages |

---

## Tâche 1 : Helpers purs `cv-workspace.ts` (TDD)

**Fichiers :**
- Créer : `frontend/lib/cv-workspace.ts`
- Créer : `frontend/tests/cv-workspace.test.ts`

**Étape 1 : écrire les tests qui échouent**

`frontend/tests/cv-workspace.test.ts` :

```ts
import { describe, expect, it } from "vitest";
import {
  CV_LAST_RESUME_KEY,
  buildCommentSectionOptions,
  resolveCvResumeId,
  summaryOf,
  toDraft,
} from "../lib/cv-workspace";
import { emptyResumeContent } from "../lib/cv-templates";
import type { Resume } from "../lib/cv-api";

function makeResume(id: string): Resume {
  const content = emptyResumeContent();
  content.basics.first_name = "Amina";
  content.basics.last_name = "Benali";
  content.basics.headline = "Cheffe de projet";
  return {
    id,
    title: `CV ${id}`,
    template_key: "modern",
    accent_color: "#4f46e5",
    font_family: "inter",
    font_size: 11,
    line_spacing: 1.4,
    language: "fr",
    job_description: "",
    status: "draft",
    has_photo: false,
    content,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-02T00:00:00Z",
  } as Resume;
}

describe("resolveCvResumeId", () => {
  const resumes = [{ id: "a" }, { id: "b" }];

  it("priorise l'identifiant de l'URL s'il correspond à un CV", () => {
    expect(resolveCvResumeId(resumes, "b", "a")).toBe("b");
  });

  it("ignore un identifiant d'URL inconnu et utilise le dernier CV mémorisé", () => {
    expect(resolveCvResumeId(resumes, "inconnu", "a")).toBe("a");
  });

  it("retombe sur le premier CV (le plus récent) si rien n'est mémorisé", () => {
    expect(resolveCvResumeId(resumes, null, null)).toBe("a");
  });

  it("retourne null quand la liste est vide", () => {
    expect(resolveCvResumeId([], "a", "b")).toBeNull();
  });
});

describe("toDraft / summaryOf", () => {
  it("produit un draft complet avec les tableaux par défaut", () => {
    const resume = makeResume("r1");
    const draft = toDraft(resume);
    expect(draft.title).toBe("CV r1");
    expect(Array.isArray(draft.content.section_order)).toBe(true);
    expect(Array.isArray(draft.content.hidden_sections)).toBe(true);
  });

  it("calcule le résumé affichable (nom, titre, date)", () => {
    const summary = summaryOf(makeResume("r1"));
    expect(summary.fullName).toBe("Amina Benali");
    expect(summary.headline).toBe("Cheffe de projet");
    expect(summary.updatedAt).toBe("2026-01-02T00:00:00Z");
  });
});

describe("buildCommentSectionOptions", () => {
  it("inclut les sections standard et les sections personnalisées", () => {
    const content = emptyResumeContent();
    content.custom_sections = [
      { title: "Bénévolat", items: [] },
      { title: "", items: [] },
    ] as never;

    const options = buildCommentSectionOptions(content, "fr");
    expect(options.some((o) => o.key === "experiences")).toBe(true);
    expect(options).toContainEqual({ key: "custom_sections:0", label: "Bénévolat" });
    expect(options).toContainEqual({
      key: "custom_sections:1",
      label: "Section personnalisée 2",
    });
  });

  it("retourne un tableau vide sans contenu", () => {
    expect(buildCommentSectionOptions(null, "fr")).toEqual([]);
  });
});

describe("CV_LAST_RESUME_KEY", () => {
  it("utilise la clé localStorage prévue", () => {
    expect(CV_LAST_RESUME_KEY).toBe("cv-last-resume");
  });
});
```

**Étape 2 : lancer le test et vérifier l'échec**

```bash
npx vitest run tests/cv-workspace.test.ts
```

Attendu : échec car `../lib/cv-workspace` n'existe pas.

**Étape 3 : implémenter `frontend/lib/cv-workspace.ts`**

```ts
import type {
  CvLanguage,
  Resume,
  ResumeContent,
  ResumeDraft,
  ResumeSummary,
} from "@/lib/cv-api";
import { CV_SECTION_KEYS, cvLabels } from "@/lib/cv-templates";

export const CV_LAST_RESUME_KEY = "cv-last-resume";

export type CommentSectionOption = {
  key: string;
  label: string;
};

export function readLastResumeId(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(CV_LAST_RESUME_KEY);
  } catch {
    return null;
  }
}

export function rememberResumeId(id: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (id) window.localStorage.setItem(CV_LAST_RESUME_KEY, id);
    else window.localStorage.removeItem(CV_LAST_RESUME_KEY);
  } catch {
    // stockage indisponible : la sélection reste en mémoire
  }
}

export function resolveCvResumeId(
  resumes: Pick<Resume, "id">[],
  queryId: string | null,
  storedId: string | null,
): string | null {
  if (resumes.length === 0) return null;
  const ids = new Set(resumes.map((resume) => resume.id));
  if (queryId && ids.has(queryId)) return queryId;
  if (storedId && ids.has(storedId)) return storedId;
  return resumes[0].id;
}

export function toDraft(resume: Resume): ResumeDraft {
  return {
    id: resume.id,
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    font_family: resume.font_family,
    font_size: resume.font_size,
    line_spacing: resume.line_spacing,
    language: resume.language,
    job_description: resume.job_description ?? "",
    content: {
      ...resume.content,
      section_order: resume.content.section_order ?? [...CV_SECTION_KEYS],
      hidden_sections: resume.content.hidden_sections ?? [],
    },
  };
}

export function summaryOf(resume: Resume): ResumeSummary {
  return {
    id: resume.id,
    title: resume.title,
    templateKey: resume.template_key,
    language: resume.language,
    updatedAt: resume.updated_at,
    fullName: `${resume.content.basics.first_name} ${resume.content.basics.last_name}`.trim(),
    headline: resume.content.basics.headline,
  };
}

export function buildCommentSectionOptions(
  content: ResumeContent | null | undefined,
  language: CvLanguage,
): CommentSectionOption[] {
  if (!content) return [];
  const labels = cvLabels(language);
  const standard = CV_SECTION_KEYS.map((key) => {
    if (key === "summary") {
      return { key, label: labels.profile };
    }
    if (key === "custom_sections") {
      return {
        key,
        label: language === "en" ? "Custom sections" : "Sections personnalisées",
      };
    }
    return { key, label: labels[key] ?? key };
  });
  const custom = (content.custom_sections ?? []).map((section, index) => ({
    key: `custom_sections:${index}`,
    label:
      section.title?.trim() ||
      (language === "en" ? `Custom section ${index + 1}` : `Section personnalisée ${index + 1}`),
  }));
  return [...standard, ...custom];
}
```

Vérifier les signatures réelles dans `frontend/lib/cv-api.ts` (`CvLanguage`, `ResumeDraft`, `ResumeSummary`, `template_key`, `templateKey`) et dans `frontend/lib/cv-templates.ts` (`cvLabels` retourne-t-il `profile` ? Sinon utiliser le libellé réel de la section `summary`, sans changer les libellés existants de `/cv`). Adapter strictement aux types réels avant de lancer.

**Étape 4 : lancer le test et vérifier le succès**

```bash
npx vitest run tests/cv-workspace.test.ts
```

Attendu : tous les tests passent.

---

## Tâche 2 : Combler les sous-menus de navigation (état React)

**Fichier :** `frontend/components/layout/app-shell.tsx` (`NavSection`, lignes ~242-301)

**Étape 1 : test E2E d'abord**

Créer `frontend/e2e/cv-tools.spec.ts` avec le test suivant (les helpers `mockWorkspace`/`mockResume` seront complétés en tâche 10) :

```ts
import { test, expect } from "@playwright/test";

test("le sous-menu Mon CV s'ouvre et navigue vers Analyse ATS", async ({ page }) => {
  await mockWorkspace(page);
  await page.goto("/cv/analysis");
  await page.getByRole("button", { name: "Mon CV" }).click();
  const link = page.getByRole("link", { name: "Analyse ATS" });
  await expect(link).toBeVisible();
  await expect(link).toHaveAttribute("href", "/cv/analysis");
  await link.click();
  await expect(page).toHaveURL(/\/cv\/analysis/);
});
```

Lancer `npx playwright test e2e/cv-tools.spec.ts -g "sous-menu Mon CV"` et vérifier l'échec (le lien reste invisible/caché : `opacity-0 pointer-events-none` piloté par le `useRef`).

**Étape 2 : corriger `NavSection`**

Remplacer l'état `open` basé sur `openRef`/`useRef` par `useState(false)` :

```tsx
function NavSection({ section, activePath, expanded, onToggleExpanded }: ...) {
  const [open, setOpen] = useState(expanded || isActive);
  const active = isActive || hasActiveChild;

  useEffect(() => {
    if (expanded || isActive) setOpen(true);
  }, [expanded, isActive]);

  const toggle = () => {
    setOpen((value) => {
      const next = !value;
      if (!next) onToggleExpanded?.();
      return next;
    });
  };

  return (
    <li>
      <button
        type="button"
        aria-expanded={open}
        aria-controls={`nav-sub-${section.id}`}
        onClick={toggle}
        className={...}
      >
        ... libellé et chevron (rotation selon `open`) ...
      </button>
      <ul
        id={`nav-sub-${section.id}`}
        className={cn(
          "mt-1 space-y-1 overflow-hidden pl-3 transition-all duration-200",
          open ? "max-h-96 opacity-100" : "pointer-events-none max-h-0 opacity-0",
        )}
      >
        ... liens ...
      </ul>
    </li>
  );
}
```

Conserver les classes existantes du bouton/liens et l'appel `onToggleExpanded` (accordéon d'un seul groupe ouvert) : ne changer que la source de vérité de `open` et ajouter `aria-expanded`/`aria-controls`. Vérifier que `useState` est importé.

**Étape 3 : relancer le test ciblé** après avoir ajouté `mockWorkspace` (ou avec `page.route` minimal si tâche 10 pas encore faite). Attendu : le sous-menu s'ouvre, le lien est cliquable, l'URL change.

---

## Tâche 3 : Hook `useCvWorkspace` et en-tête commun

**Fichiers :**
- Créer : `frontend/lib/use-cv-workspace.ts`
- Créer : `frontend/components/cv/workspace-header.tsx`

**Étape 1 : implémenter le hook**

```ts
"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { cvApi, type Resume, type ResumeDraft } from "@/lib/cv-api";
import {
  readLastResumeId,
  rememberResumeId,
  resolveCvResumeId,
  summaryOf,
  toDraft,
} from "@/lib/cv-workspace";

export type CvWorkspaceNotice = { type: "success" | "error"; text: string } | null;

export function useCvWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const queryId = searchParams.get("resume");

  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [resume, setResume] = useState<Resume | null>(null);
  const [draft, setDraft] = useState<ResumeDraft | null>(null);
  const [loadingList, setLoadingList] = useState(true);
  const [loadingResume, setLoadingResume] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<CvWorkspaceNotice>(null);
  const [listRefreshKey, setListRefreshKey] = useState(0);
  const requestRef = useRef(0);

  const reloadList = useCallback(() => setListRefreshKey((key) => key + 1), []);

  const refreshResume = useCallback(async (id: string) => {
    setLoadingResume(true);
    try {
      const fresh = await cvApi.get(id);
      setResume(fresh);
      setDraft(toDraft(fresh));
      setResumes((items) =>
        items.map((item) => (item.id === fresh.id ? fresh : item)),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Impossible de charger ce CV.");
    } finally {
      setLoadingResume(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    setLoadingList(true);
    setError(null);
    cvApi
      .list()
      .then((items) => {
        if (cancelled) return;
        setResumes(items);
        const nextId = resolveCvResumeId(items, queryId, readLastResumeId());
        setSelectedId(nextId);
        if (nextId) rememberResumeId(nextId);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : "Impossible de charger vos CV.");
      })
      .finally(() => {
        if (!cancelled) setLoadingList(false);
      });
    return () => {
      cancelled = true;
    };
  }, [queryId, listRefreshKey]);

  useEffect(() => {
    if (!selectedId) {
      setResume(null);
      setDraft(null);
      return;
    }
    const requestId = ++requestRef.current;
    setLoadingResume(true);
    setError(null);
    cvApi
      .get(selectedId)
      .then((fresh) => {
        if (requestRef.current !== requestId) return;
        setResume(fresh);
        setDraft(toDraft(fresh));
      })
      .catch((err) => {
        if (requestRef.current !== requestId) return;
        setError(err instanceof Error ? err.message : "Impossible de charger ce CV.");
      })
      .finally(() => {
        if (requestRef.current === requestId) setLoadingResume(false);
      });
  }, [selectedId]);

  const selectResumeId = useCallback(
    (id: string) => {
      setSelectedId(id);
      rememberResumeId(id);
      const params = new URLSearchParams(searchParams.toString());
      params.set("resume", id);
      router.replace(`?${params.toString()}`, { scroll: false });
    },
    [router, searchParams],
  );

  const summaries = useMemo(() => resumes.map(summaryOf), [resumes]);

  return {
    resumes,
    summaries,
    selectedId,
    resume,
    draft,
    loadingList,
    loadingResume,
    loading: loadingList || loadingResume,
    error,
    notice,
    setError,
    setNotice,
    selectResumeId,
    refreshResume,
    reloadList,
  };
}
```

Adapter les noms de méthodes `cvApi.list/get` aux exports réels de `frontend/lib/cv-api.ts` (déjà utilisés par `/cv`, ex. `cvApi.listResumes()`/`cvApi.getResume(id)` si tel est le nom exact). Vérifier aussi le type de retour de liste et le nom du helper `emptyResumeContent`.

**Étape 2 : implémenter l'en-tête et les états**

`frontend/components/cv/workspace-header.tsx` :

```tsx
"use client";

import type { ReactNode } from "react";
import { AlertCircle, ChevronDown } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import type { ResumeSummary } from "@/lib/cv-api";

export function CvWorkspaceHeader({
  title,
  description,
  summaries,
  selectedId,
  onSelect,
  actions,
}: {
  title: string;
  description: string;
  summaries: ResumeSummary[];
  selectedId: string | null;
  onSelect: (id: string) => void;
  actions?: ReactNode;
}) {
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
          <p className="text-muted-foreground">{description}</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {summaries.length > 0 && (
            <Select value={selectedId ?? undefined} onValueChange={onSelect}>
              <SelectTrigger className="w-64">
                <SelectValue placeholder="Choisir un CV" />
              </SelectTrigger>
              <SelectContent>
                {summaries.map((summary) => (
                  <SelectItem key={summary.id} value={summary.id}>
                    {summary.displayTitle}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          {actions}
        </div>
      </div>
    </div>
  );
}

export function CvWorkspaceError({ message }: { message: string }) {
  return (
    <Alert variant="destructive">
      <AlertCircle className="h-4 w-4" />
      <AlertDescription>{message}</AlertDescription>
    </Alert>
  );
}

export function CvWorkspaceLoading() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-10 w-56" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

export function CvWorkspaceNoResume({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent>
        <p className="text-sm text-muted-foreground">
          Créez un CV ou importez-en un depuis la page Mon CV pour utiliser cet outil.
        </p>
      </CardContent>
    </Card>
  );
}
```

Vérifier si `frontend/components/ui/select.tsx` existe (sinon utiliser un `<select>` natif stylé comme les autres formulaires du projet, ou un menu existant). Vérifier le champ exact de `ResumeSummary` pour le libellé (`displayTitle` à adapter à `title`/`fullName` réels). Ne pas introduire de nouvelle dépendance.

**Étape 3 : vérifier le typecheck**

```bash
npx tsc --noEmit
```

Attendu : pas d'erreur sur les nouveaux fichiers (les pages pas encore créées peuvent être ignorées).

---

## Tâche 4 : Découper `SharePanel`

**Fichiers :**
- Créer : `frontend/components/cv/public-share-panel.tsx`
- Créer : `frontend/components/cv/collaborators-panel.tsx`
- Modifier : `frontend/components/cv/share-panel.tsx`

**Étape 1 : extraire la carte « Lien public »**

Dans `public-share-panel.tsx`, déplacer depuis `share-panel.tsx` :
- l'état `token`, `busy`, `notice` lié au partage public et l'effet `cvApi.getShare(resumeId)` ;
- la carte `Lien public` complète (URL `/cv/public/${token}`, boutons copier/activer/désactiver, avertissement de confidentialité) ;
- les handlers `enableShare`, `disableShare`, `copyShareUrl`.

Signature :

```tsx
export function PublicSharePanel({
  resumeId,
  onNotice,
}: {
  resumeId: string;
  onNotice?: (notice: string) => void;
}) { ... }
```

Conserver exactement le même JSX (mêmes titres, descriptions, boutons, classes, `Card`/`CardHeader`/`CardContent`).

**Étape 2 : extraire la carte « Collaborateurs »**

Dans `collaborators-panel.tsx`, déplacer :
- l'état `collaborators` et l'effet `cvApi.listCollaborators(resumeId)` ;
- l'appel `cvApi.listCollaborators` après activation du partage (si le partage public conditionnait l'affichage des collaborateurs, accepter une prop `shareEnabled?: boolean` et un callback `onShareEnabledChange?: (enabled: boolean) => void` pour que le parent recompose le même comportement) ;
- la carte `Collaborateurs` complète et le bouton d'ajout/copie du lien (selon implémentation actuelle).

Signature :

```tsx
export function CollaboratorsPanel({
  resumeId,
  shareEnabled,
  onNotice,
}: {
  resumeId: string;
  shareEnabled?: boolean;
  onNotice?: (notice: string) => void;
}) { ... }
```

**Étape 3 : recomposer `SharePanel` à l'identique**

`share-panel.tsx` devient un conteneur qui rend les deux cartes dans le même ordre et avec le même espacement qu'avant :

```tsx
"use client";

import { useState } from "react";
import { CollaboratorsPanel } from "@/components/cv/collaborators-panel";
import { PublicSharePanel } from "@/components/cv/public-share-panel";

export function SharePanel({
  resumeId,
  onNotice,
}: {
  resumeId: string;
  onNotice?: (notice: string) => void;
}) {
  const [shareEnabled, setShareEnabled] = useState(false);

  return (
    <div className="space-y-6">
      <PublicSharePanel
        resumeId={resumeId}
        onNotice={onNotice}
        onShareEnabledChange={setShareEnabled}
      />
      <CollaboratorsPanel resumeId={resumeId} shareEnabled={shareEnabled} onNotice={onNotice} />
    </div>
  );
}
```

Ajouter `onShareEnabledChange` à `PublicSharePanel` s'il n'était pas nécessaire dans le JSX d'origine : ne modifier le comportement que si l'état partagé l'exige ; sinon laisser les deux cartes indépendantes comme avant.

**Étape 4 : vérifier**

```bash
npx tsc --noEmit && npx playwright test e2e/cv.spec.ts
```

Attendu : tests CV existants verts, aucun changement de `/cv` visible.

---

## Tâche 5 : Extraire `AnalysisResultView` et créer Analyse ATS + Matching Offre

**Fichier modifié :** `frontend/components/cv/job-analysis-panel.tsx`

**Étape 1 : exporter le rendu des résultats**

Extraire le bloc JSX qui affiche `AnalysisResult` (score ATS, checks, mots-clés, verbes, dates, champs manquants, corrections) en :

```tsx
export function AnalysisResultView({
  analysis,
  onAddMissingSkills,
}: {
  analysis: AnalysisResult;
  onAddMissingSkills?: (skills: string[]) => void;
}) { ... }
```

`JobAnalysisPanel` appelle ensuite `<AnalysisResultView analysis={analysis} onAddMissingSkills={onAddMissingSkills} />` sans changer le rendu. Vérifier les props réelles de `AnalysisResult` dans `lib/cv-api.ts`.

**Étape 2 : page Analyse ATS** `frontend/app/(dashboard)/cv/analysis/page.tsx`

```tsx
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { AnalysisResultView } from "@/components/cv/job-analysis-panel";
import {
  CvWorkspaceError,
  CvWorkspaceHeader,
  CvWorkspaceLoading,
  CvWorkspaceNoResume,
} from "@/components/cv/workspace-header";
import { useCvWorkspace } from "@/lib/use-cv-workspace";
import { cvApi, type AnalysisResult } from "@/lib/cv-api";

export default function CvAnalysisPage() {
  const workspace = useCvWorkspace();
  const [busy, setBusy] = useState(false);
  const [analysis, setAnalysis] = useState<AnalysisResult | null>(null);

  const runAnalysis = async () => {
    if (!workspace.resume) return;
    setBusy(true);
    workspace.setError(null);
    try {
      const result = await cvApi.analyzeJob({
        content: workspace.resume.content,
        language: workspace.resume.language,
      });
      setAnalysis(result);
    } catch (err) {
      workspace.setError(err instanceof Error ? err.message : "Analyse impossible.");
    } finally {
      setBusy(false);
    }
  };

  if (workspace.loadingList) return <CvWorkspaceLoading />;

  return (
    <div className="space-y-6">
      <CvWorkspaceHeader
        title="Analyse ATS"
        description="Vérifiez la lisibilité de votre CV par les systèmes de suivi des candidatures."
        summaries={workspace.summaries}
        selectedId={workspace.selectedId}
        onSelect={workspace.selectResumeId}
      />
      {workspace.error && <CvWorkspaceError message={workspace.error} />}
      {!workspace.selectedId && !workspace.loadingList && (
        <CvWorkspaceNoResume
          title="Aucun CV à analyser"
          description="Créez un CV pour lancer une analyse ATS."
        />
      )}
      {workspace.resume && (
        <>
          <Card>
            <CardHeader>
              <CardTitle>{workspace.resume.title}</CardTitle>
              <CardDescription>
                L'analyse porte sur le CV sélectionné, sans offre cible.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Button onClick={runAnalysis} disabled={busy}>
                {busy ? "Analyse en cours..." : "Lancer l'analyse ATS"}
              </Button>
            </CardContent>
          </Card>
          {analysis && <AnalysisResultView analysis={analysis} />}
        </>
      )}
    </div>
  );
}
```

Adapter l'appel à la méthode réelle d'analyse du client (`cvApi.analyze`/`analyzeResume` avec `AnalysisRequest`) et le type de retour exact (`AnalysisResult`). Si le résultat d'analyse est stocké dans le résultat de matching avec `ats_score`, réutiliser les mêmes champs que `/cv`.

**Étape 3 : page Matching Offre** `frontend/app/(dashboard)/cv/job-match/page.tsx`

Copier la structure ci-dessus avec :
- titre « Matching Offre », description « Comparez votre CV à une offre d'emploi ciblée. » ;
- un `<textarea>` (mêmes classes que `JobAnalysisPanel` pour l'offre) ou le composant `Textarea` existant, label « Description de l'offre », valeur initialisée depuis `workspace.resume?.job_description ?? ""`, mise à jour via `setJobDescription` ;
- bouton désactivé si `busy` ou `jobDescription.trim().length === 0` ;
- appel `cvApi.analyze` avec `{ content: workspace.resume.content, job_description: jobDescription, language: workspace.resume.language }` ;
- rendu `<AnalysisResultView analysis={analysis} onAddMissingSkills={(skills) => ...} />` (si l'ajout de compétences manquantes n'a pas de sens sur cette page sans édition, omettre le callback ; sinon afficher un message de succès et recharger le CV après `cvApi.update` — préférer l'omission pour ne pas dupliquer l'édition) ;
- afficher le score de correspondance et les mots-clés tels qu'ils ressortent d'`AnalysisResultView` (ne pas réinventer le rendu).

**Étape 4 : vérifier**

```bash
npx tsc --noEmit
```

Ajouter les tests E2E correspondants en tâche 10.

---

## Tâche 6 : Page Suggestions IA

**Fichier :** `frontend/app/(dashboard)/cv/suggestions/page.tsx`

Réutiliser `AiSuggestPayload`/`AiSuggestResult` de `lib/cv-api.ts` et le pattern de l'étape IA de `/cv` (boutons de génération, textarea/aperçu, avertissements).

```tsx
"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Textarea } from "@/components/ui/textarea";
import {
  CvWorkspaceError,
  CvWorkspaceHeader,
  CvWorkspaceLoading,
  CvWorkspaceNoResume,
} from "@/components/cv/workspace-header";
import { useCvWorkspace } from "@/lib/use-cv-workspace";
import { cvApi, type AiSuggestResult } from "@/lib/cv-api";

type SuggestionKind = "profile" | "description" | "achievements";

export default function CvSuggestionsPage() {
  const workspace = useCvWorkspace();
  const [kind, setKind] = useState<SuggestionKind>("profile");
  const [context, setContext] = useState("");
  const [currentText, setCurrentText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<AiSuggestResult | null>(null);

  const generate = async () => {
    if (!workspace.resume) return;
    setBusy(true);
    workspace.setError(null);
    try {
      const payload = {
        kind,
        language: workspace.resume.language,
        current_text: currentText.trim() || undefined,
        context: context.trim() || undefined,
        resume_id: workspace.resume.id,
      };
      const response = await cvApi.aiSuggest(payload);
      setResult(response);
      const suggested = response.description ?? response.text;
      if (suggested) setCurrentText(suggested);
    } catch (err) {
      workspace.setError(err instanceof Error ? err.message : "Suggestion impossible.");
    } finally {
      setBusy(false);
    }
  };

  if (workspace.loadingList) return <CvWorkspaceLoading />;

  return (
    <div className="space-y-6">
      <CvWorkspaceHeader
        title="Suggestions IA"
        description="Obtenez des propositions de rédaction pour votre profil et vos expériences."
        summaries={workspace.summaries}
        selectedId={workspace.selectedId}
        onSelect={workspace.selectResumeId}
      />
      {workspace.error && <CvWorkspaceError message={workspace.error} />}
      {!workspace.selectedId && !workspace.loadingList && (
        <CvWorkspaceNoResume
          title="Aucun CV à améliorer"
          description="Créez un CV pour demander des suggestions IA."
        />
      )}
      {workspace.resume && (
        <Card>
          <CardHeader>
            <CardTitle>{workspace.resume.title}</CardTitle>
            <CardDescription>Choisissez le type de suggestion à générer.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex flex-wrap gap-2">
              <Button
                variant={kind === "profile" ? "default" : "outline"}
                onClick={() => setKind("profile")}
              >
                Profil
              </Button>
              <Button
                variant={kind === "description" ? "default" : "outline"}
                onClick={() => setKind("description")}
              >
                Description
              </Button>
              <Button
                variant={kind === "achievements" ? "default" : "outline"}
                onClick={() => setKind("achievements")}
              >
                Réalisations
              </Button>
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium" htmlFor="suggestion-current-text">
                Texte actuel
              </label>
              <Textarea
                id="suggestion-current-text"
                value={currentText}
                onChange={(event) => setCurrentText(event.target.value)}
                rows={4}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-sm font-medium" htmlFor="suggestion-context">
                Contexte (facultatif)
              </label>
              <Textarea
                id="suggestion-context"
                value={context}
                onChange={(event) => setContext(event.target.value)}
                rows={3}
              />
            </div>
            <Button onClick={generate} disabled={busy}>
              {busy ? "Génération..." : "Générer des suggestions"}
            </Button>
            {result && (
              <div className="space-y-2 rounded-md border p-4">
                {result.provider && (
                  <p className="text-xs text-muted-foreground">
                    Fournisseur : {result.provider}
                    {result.model ? ` · ${result.model}` : ""}
                  </p>
                )}
                {result.text && <p className="whitespace-pre-wrap text-sm">{result.text}</p>}
                {result.description && (
                  <p className="whitespace-pre-wrap text-sm">{result.description}</p>
                )}
                {result.variants?.map((variant, index) => (
                  <p key={index} className="whitespace-pre-wrap text-sm">{variant}</p>
                ))}
                {result.warnings?.map((warning, index) => (
                  <p key={index} className="text-sm text-amber-600">{warning}</p>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
```

Adapter le nom réel de la méthode IA du client (`cvApi.suggestAi`/`generateAiSuggestion`) et les valeurs exactes de `AiSuggestPayload.kind` (utiliser les littéraux existants de `/cv`). Vérifier l'existence de `Textarea` dans `components/ui` ; sinon utiliser `<textarea className="...">` avec les classes des autres champs du projet.

---

## Tâche 7 : Pages Historique et Commentaires

### 7a. Historique — `frontend/app/(dashboard)/cv/history/page.tsx`

```tsx
"use client";

import { useState } from "react";
import { HistoryPanel } from "@/components/cv/history-panel";
import {
  CvWorkspaceError,
  CvWorkspaceHeader,
  CvWorkspaceLoading,
  CvWorkspaceNoResume,
} from "@/components/cv/workspace-header";
import { useCvWorkspace } from "@/lib/use-cv-workspace";

export default function CvHistoryPage() {
  const workspace = useCvWorkspace();
  const [restoring, setRestoring] = useState(false);

  const handleRestore = async (restored: Parameters<typeof workspace.refreshResume>[0] extends never ? never : import("@/lib/cv-api").Resume) => {
    setRestoring(true);
    try {
      await workspace.refreshResume(restored.id);
      workspace.setNotice({ type: "success", text: "Version restaurée." });
    } finally {
      setRestoring(false);
    }
  };

  if (workspace.loadingList) return <CvWorkspaceLoading />;

  return (
    <div className="space-y-6">
      <CvWorkspaceHeader
        title="Historique"
        description="Consultez et restaurez les versions précédentes de votre CV."
        summaries={workspace.summaries}
        selectedId={workspace.selectedId}
        onSelect={workspace.selectResumeId}
      />
      {workspace.error && <CvWorkspaceError message={workspace.error} />}
      {workspace.notice && (
        <p className="text-sm text-muted-foreground">{workspace.notice.text}</p>
      )}
      {!workspace.selectedId && !workspace.loadingList && (
        <CvWorkspaceNoResume
          title="Aucun historique"
          description="Créez un CV pour suivre ses versions."
        />
      )}
      {workspace.draft && (
        <HistoryPanel
          resumeId={workspace.draft.id}
          current={workspace.draft}
          onRestore={handleRestore}
        />
      )}
      {restoring && <p className="text-sm text-muted-foreground">Restauration...</p>}
    </div>
  );
}
```

`HistoryPanel` reçoit `{ resumeId, current: ResumeDraft, onRestore: (resume: Resume) => void }`. Si `HistoryPanel` s'attend à un `Resume` complet et non un `ResumeDraft`, adapter `current`/`onRestore` aux props réelles lues dans `components/cv/history-panel.tsx` sans modifier son comportement. Remplacer le type inline alambiqué de `handleRestore` par le type réel importé (`Resume`) une fois vérifié.

### 7b. Commentaires — `frontend/app/(dashboard)/cv/comments/page.tsx`

```tsx
"use client";

import { useMemo } from "react";
import { CommentsPanel } from "@/components/cv/comments-panel";
import {
  CvWorkspaceError,
  CvWorkspaceHeader,
  CvWorkspaceLoading,
  CvWorkspaceNoResume,
} from "@/components/cv/workspace-header";
import { buildCommentSectionOptions } from "@/lib/cv-workspace";
import { useCvWorkspace } from "@/lib/use-cv-workspace";

export default function CvCommentsPage() {
  const workspace = useCvWorkspace();
  const sectionOptions = useMemo(
    () =>
      workspace.resume
        ? buildCommentSectionOptions(workspace.resume.content, workspace.resume.language)
        : [],
    [workspace.resume],
  );

  if (workspace.loadingList) return <CvWorkspaceLoading />;

  return (
    <div className="space-y-6">
      <CvWorkspaceHeader
        title="Commentaires"
        description="Échangez des retours ciblés par section avec vos collaborateurs."
        summaries={workspace.summaries}
        selectedId={workspace.selectedId}
        onSelect={workspace.selectResumeId}
      />
      {workspace.error && <CvWorkspaceError message={workspace.error} />}
      {!workspace.selectedId && !workspace.loadingList && (
        <CvWorkspaceNoResume
          title="Aucun commentaire"
          description="Créez un CV pour recevoir des commentaires par section."
        />
      )}
      {workspace.resume && (
        <CommentsPanel resumeId={workspace.resume.id} sectionOptions={sectionOptions} />
      )}
    </div>
  );
}
```

Vérifier le type exact de `sectionOptions` attendu par `CommentsPanel` (`{ value,label }` vs `{ key,label }`) et mapper dans `buildCommentSectionOptions` ou dans la page selon le contrat existant.

---

## Tâche 8 : Pages Lien public et Collaborateurs

### 8a. `frontend/app/(dashboard)/cv/share/page.tsx`

```tsx
"use client";

import { PublicSharePanel } from "@/components/cv/public-share-panel";
import {
  CvWorkspaceError,
  CvWorkspaceHeader,
  CvWorkspaceLoading,
  CvWorkspaceNoResume,
} from "@/components/cv/workspace-header";
import { useCvWorkspace } from "@/lib/use-cv-workspace";

export default function CvSharePage() {
  const workspace = useCvWorkspace();
  if (workspace.loadingList) return <CvWorkspaceLoading />;

  return (
    <div className="space-y-6">
      <CvWorkspaceHeader
        title="Lien public"
        description="Activez un lien de partage pour votre CV public."
        summaries={workspace.summaries}
        selectedId={workspace.selectedId}
        onSelect={workspace.selectResumeId}
      />
      {workspace.error && <CvWorkspaceError message={workspace.error} />}
      {workspace.notice && (
        <p className="text-sm text-muted-foreground">{workspace.notice.text}</p>
      )}
      {!workspace.selectedId && !workspace.loadingList && (
        <CvWorkspaceNoResume
          title="Aucun CV à partager"
          description="Créez un CV pour générer un lien public."
        />
      )}
      {workspace.resume && (
        <PublicSharePanel
          resumeId={workspace.resume.id}
          onNotice={(text) => workspace.setNotice({ type: "success", text })}
        />
      )}
    </div>
  );
}
```

### 8b. `frontend/app/(dashboard)/cv/collaborators/page.tsx`

Même structure avec `title="Collaborateurs"`, description « Invitez des collaborateurs à consulter et commenter votre CV. », rendu de `<CollaboratorsPanel resumeId={workspace.resume.id} shareEnabled onNotice={...} />`. Comme la page est dédiée aux collaborateurs, passer `shareEnabled` à `true` afin que la liste s'affiche même si le lien public n'est pas géré ici (vérifier la logique réelle de `CollaboratorsPanel`).

Vérifier `npx tsc --noEmit`.

---

## Tâche 9 : Extraire l'assistant d'import et l'import LinkedIn, créer les pages

**Fichier créé :** `frontend/components/cv/import-panel.tsx`

Objectif : déplacer de `/cv` vers ce composant les blocs suivants **sans changer leur rendu** :
- la carte assistant d'import (onglets/collage fichier, zone drag & drop `importDragActive`, boutons de génération, avertissements `importWarnings`, photo `parsedPhoto`, progression `importStep`/extraction) ;
- la carte import LinkedIn (champ URL `linkedinUrl`, conseils `linkedinTips`, état OAuth `linkedinAuthorize`/`linkedinAuthorize` callback localStorage, bouton d'import).

Signatures proposées (à ajuster aux blocs réels de `app/(dashboard)/cv/page.tsx` sans changer les props internes) :

```tsx
export function CvImportWizard({
  importStep,
  parsedContent,
  parsedPhoto,
  importWarnings,
  importDragActive,
  busy,
  onImportFile,
  onToggleDrag,
  onPasteFile,
  onReset,
  onConfirm,
  onChangeBasics,
  onGenerate,
  onStepChange,
}: CvImportWizardProps) { ... }

export function LinkedInImportPanel({
  linkedinUrl,
  linkedinTips,
  linkedinAuthorize,
  onUrlChange,
  onImport,
}: LinkedInImportPanelProps) { ... }
```

**Étape 1 : déplacer le code depuis `/cv`**

Repérer dans `frontend/app/(dashboard)/cv/page.tsx` les blocs JSX de la carte Import et de la carte LinkedIn (`importStep`, `parsedContent`, `importDragActive`, `linkedinUrl`, etc.), les déplacer tels quels dans `import-panel.tsx`, et remplacer dans `/cv` par `<CvImportWizard ... />` et `<LinkedInImportPanel ... />` avec exactement les mêmes valeurs/handlers. Ne pas déplacer la logique métier d'autosave du CV ni les états principaux de l'éditeur si cela force un refactor massif : les props doivent refléter les handlers déjà présents (`startExtraction`, `generateImport`, `handleLinkedIn`, `resetImportWizard`, `updateParsedBasics`, etc.).

**Étape 2 : page Import** `frontend/app/(dashboard)/cv/import/page.tsx`

- Charger `useCvWorkspace` pour l'en-tête et l'éventuel CV sélectionné.
- État local minimal pour l'assistant : `draft` import local ou état nécessaire aux props de `CvImportWizard` (le composant doit pouvoir fonctionner sans CV existant).
- En cas de confirmation d'import : appeler les mêmes handlers/API que `/cv` (création du CV via `cvApi.create` ou import fichier), puis `workspace.reloadList()` et rediriger vers `/cv?resume=<id>` via `router.push` si un CV est créé.
- Conserver strictement le flux existant de `/cv` : si le wizard de `/cv` écrit dans le brouillon en cours, extraire une prop `onDraftChange` ou un callback `onImported(resume)` et brancher la page pour créer/sélectionner le CV.

**Étape 3 : page LinkedIn** `frontend/app/(dashboard)/cv/linkedin/page.tsx`

- Rend `<LinkedInImportPanel ... />` avec les mêmes handlers que `/cv`.
- Au retour OAuth `/cv/linkedin/callback`, la page callback stocke le résultat dans `localStorage` (`cv-linkedin-import`) puis redirige vers `/cv`. Pour que `/linkedin` consomme ce retour sans casser `/cv` : soit conserver la redirection callback vers `/cv` et laisser `/cv` traiter `cv-linkedin-import` comme aujourd'hui (la page `/cv/linkedin` reste un point d'entrée vers le flux OAuth), soit faire lire `cv-linkedin-import` à `/cv/linkedin` **et** à `/cv` avec suppression après lecture pour éviter une double consommation. Vérifier `app/(dashboard)/cv/linkedin/callback/page.tsx` avant de choisir ; ne modifier le callback que si nécessaire et préserver `/cv`.

**Étape 4 : vérifier la non-régression `/cv`**

```bash
npx tsc --noEmit && npx playwright test e2e/cv.spec.ts
```

Attendu : les tests existants de `/cv` (éditeur, autosave, import, historique) restent verts.

---

## Tâche 10 : E2E des sous-pages et de la sélection

**Fichier :** `frontend/e2e/cv-tools.spec.ts`

Ajouter des helpers de mock (inspirés de `frontend/e2e/cv.spec.ts` : `mockWorkspace`, `mockResume`) :

- `**/api/v1/auth/**` ou endpoints d'authentification mockés comme dans `cv.spec.ts` ;
- `GET **/api/v1/cv/resumes` → `[resumeSummary]` (ou la forme réelle utilisée par `/cv`) ;
- `GET **/api/v1/cv/resumes/r1` → CV complet avec `title: "CV Data"`, `basics.first_name/last_name`, sections vides ;
- `PATCH **/api/v1/cv/resumes/r1` → echo ;
- `POST **/api/v1/cv/analyze` (ou route réelle) → résultat d'analyse factice ;
- `GET **/api/v1/cv/resumes/r1/versions` → liste ;
- `GET/POST/DELETE` partage/collaborateurs/commentaires selon les endpoints réels.

Tests à couvrir :
1. Sous-menu « Mon CV » ouvrable, liens cliquables, `aria-expanded`.
2. `/cv/analysis?resume=r1` affiche le titre du CV, lance l'analyse et affiche le score/résultat.
3. `/cv/job-match` désactive l'analyse sans offre, puis analyse avec offre.
4. `/cv/suggestions` génère une suggestion (endpoint IA mocké) et affiche le texte.
5. `/cv/history` affiche les versions et restaure.
6. `/cv/comments` affiche les options de section (dont section personnalisée si présente).
7. `/cv/share` active/désactive le lien public et copie l'URL `/cv/public/<token>`.
8. `/cv/collaborators` affiche la liste des collaborateurs.
9. `/cv/import` et `/cv/linkedin` affichent leurs assistants sans régresser.
10. Persistance : visiter `/cv/analysis?resume=r2` puis `/cv/history` sans query sélectionne toujours `r2` (via `localStorage`).
11. `/cv` continue d'afficher l'éditeur complet et l'autosave (réutiliser les assertions de `cv.spec.ts`).

Lancer :

```bash
npx playwright test e2e/cv-tools.spec.ts
npx playwright test e2e/cv.spec.ts
```

Attendu : tous verts.

---

## Tâche 11 : Documentation et vérification finale

**Fichier modifié :** `docs/USER_GUIDE.md`

Dans la section « Mon CV », lister les 9 sous-pages et leur rôle :
- Analyse ATS : score de lisibilité du CV seul.
- Matching Offre : correspondance avec une offre ciblée.
- Suggestions IA : propositions de rédaction.
- Historique : versions et restauration.
- Lien public : activation/copie du lien `/cv/public/<token>`.
- Collaborateurs : personnes invitées.
- Commentaires : retours par section.
- Import : import de fichier/collage.
- LinkedIn : import depuis LinkedIn.

**Vérification finale (dans `frontend/`) :**

```bash
npx tsc --noEmit
npm run lint
npx vitest run
npx playwright test e2e/cv.spec.ts e2e/cv-tools.spec.ts
```

Puis vérification manuelle rapide (ou via Playwright) de `/cv` : mêmes cartes, mêmes boutons, aucune erreur console ; cliquer chaque sous-menu depuis la barre latérale pour vérifier l'ouverture/fermeture et la navigation.

**Critères d'acceptation :**
- Les 9 routes existent et sont accessibles depuis le sous-menu « Mon CV ».
- Chaque page charge le CV sélectionné (`?resume=` → localStorage → plus récent) et persiste le choix.
- `/cv` est inchangé visuellement et fonctionnellement.
- Aucun appel backend nouveau ; uniquement les endpoints existants.
- Tests unitaires, typecheck, lint, E2E CV existants et nouveaux verts.
