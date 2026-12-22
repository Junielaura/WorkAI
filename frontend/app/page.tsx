import {
  ArrowRight,
  BarChart3,
  Bot,
  FileStack,
  FileText,
  Gauge,
  Lock,
  Workflow,
} from "lucide-react";
import Link from "next/link";

import { Brand } from "@/components/brand";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge, Button, buttonVariants } from "@/components/ui";
import { cn } from "@/lib/utils";

const modules = [
  {
    icon: FileText,
    title: "Comprendre vos documents",
    description:
      "Importez PDF, DOCX, XLSX et CSV. Extraction, OCR, classification et indexation avec provenance page ou feuille.",
    tone: "text-blue",
  },
  {
    icon: FileStack,
    title: "Générer des livrables",
    description:
      "Produisez des documents DOCX, PDF, XLSX et PPTX professionnels, traçables et régénérables.",
    tone: "text-teal",
  },
  {
    icon: BarChart3,
    title: "Tableaux de bord vérifiables",
    description:
      "Des KPI calculés de façon déterministe, avec formule, unité, période et source consultables.",
    tone: "text-violet",
  },
  {
    icon: Gauge,
    title: "Rapports périodiques",
    description:
      "Programmez des rapports quotidiens ou hebdomadaires avec contrôle de fraîcheur et validation humaine.",
    tone: "text-warning",
  },
  {
    icon: Bot,
    title: "Assistant conversationnel",
    description:
      "Interrogez votre corpus autorisé en langage naturel et recevez des réponses sourcées, ou une abstention explicite.",
    tone: "text-info",
  },
  {
    icon: Workflow,
    title: "Tâches et automatisations",
    description:
      "Suivez les activités et construisez des workflows avec déclencheurs, conditions et approbations.",
    tone: "text-success",
  },
];

const advanced = [
  "Copilot multi-agents",
  "Automation Studio",
  "SmartWork Predict",
  "Knowledge Hub",
  "Marketplace",
  "Rapports partageables",
  "Collaboration",
  "Connecteurs",
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-background">
      <header className="sticky top-0 z-30 border-b border-border bg-surface/85 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 lg:px-6">
          <Brand />
          <nav className="hidden items-center gap-6 text-sm text-muted md:flex" aria-label="Sections">
            <a href="#modules" className="hover:text-foreground">Fonctionnalités</a>
            <Link href="/pricing" className="hover:text-foreground">Tarifs</Link>
            <a href="#securite" className="hover:text-foreground">Sécurité</a>
          </nav>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link href="/login" className={cn(buttonVariants({ variant: "ghost", size: "md" }))}>
              Connexion
            </Link>
            <Link href="/register" className={cn(buttonVariants({ variant: "primary", size: "md" }))}>
              Commencer
            </Link>
          </div>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-4 pb-16 pt-16 lg:px-6 lg:pt-24">
          <div className="mx-auto max-w-3xl text-center">
            <Badge variant="violet" className="mb-5">
              IA documentaire traçable et vérifiable
            </Badge>
            <h1 className="text-balance text-4xl font-semibold leading-tight tracking-tight text-foreground sm:text-5xl">
              Transformez vos documents et données en{" "}
              <span className="text-blue">décisions exploitables</span>.
            </h1>
            <p className="mx-auto mt-5 max-w-2xl text-pretty text-base text-muted sm:text-lg">
              SmartWork AI centralise vos documents, interroge votre corpus avec des réponses
              sourcées, génère vos livrables et programme vos rapports — avec des calculs
              déterministes et une validation humaine à chaque étape sensible.
            </p>
            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link
                href="/register"
                className={cn(buttonVariants({ variant: "primary", size: "lg" }))}
              >
                Créer un compte gratuit
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/pricing"
                className={cn(buttonVariants({ variant: "secondary", size: "lg" }))}
              >
                Découvrir les offres
              </Link>
            </div>
            <p className="mt-3 text-xs text-muted">
              Offre Free incluse à l&apos;inscription. Aucune carte bancaire requise pour démarrer.
            </p>
          </div>
        </section>

        <section id="modules" className="mx-auto max-w-6xl px-4 py-12 lg:px-6">
          <div className="mb-10 max-w-2xl">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              Une plateforme, six modules cohérents
            </h2>
            <p className="mt-2 text-muted">
              Chaque module partage les mêmes garanties : permissions côté serveur, provenance des
              sources et traçabilité des traitements.
            </p>
          </div>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {modules.map((module) => {
              const Icon = module.icon;
              return (
                <article
                  key={module.title}
                  className="rounded-xl border border-border bg-surface p-5 shadow-card transition hover:shadow-lifted"
                >
                  <span className="grid h-10 w-10 place-items-center rounded-lg bg-background">
                    <Icon className={cn("h-5 w-5", module.tone)} />
                  </span>
                  <h3 className="mt-4 font-semibold text-foreground">{module.title}</h3>
                  <p className="mt-1.5 text-sm text-muted">{module.description}</p>
                </article>
              );
            })}
          </div>
        </section>

        <section className="border-y border-border bg-surface">
          <div className="mx-auto max-w-6xl px-4 py-12 lg:px-6">
            <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-center">
              <div className="max-w-xl">
                <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
                  Capacités avancées
                </h2>
                <p className="mt-2 text-muted">
                  Étendez votre espace de travail avec des agents spécialisés, des automatisations
                  et une base de connaissances partagée.
                </p>
              </div>
              <div className="flex max-w-xl flex-wrap gap-2">
                {advanced.map((item) => (
                  <Badge key={item} variant="neutral" className="px-3 py-1 text-xs">
                    {item}
                  </Badge>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section id="securite" className="mx-auto max-w-6xl px-4 py-14 lg:px-6">
          <div className="grid gap-6 lg:grid-cols-3">
            <div className="lg:col-span-1">
              <span className="grid h-10 w-10 place-items-center rounded-lg bg-primary text-white">
                <Lock className="h-5 w-5" />
              </span>
              <h2 className="mt-4 text-2xl font-semibold tracking-tight">
                La sécurité et la confiance par défaut
              </h2>
              <p className="mt-2 text-sm text-muted">
                Les espaces privés sont isolés par organisation. Les permissions sont appliquées
                côté serveur avant toute recherche, et les agents ne peuvent jamais dépasser les
                droits de l&apos;utilisateur.
              </p>
            </div>
            <ul className="grid gap-4 sm:grid-cols-2 lg:col-span-2">
              {[
                ["Isolation multi-organisation", "Chaque donnée est rattachée à un tenant et contrôlée à chaque requête."],
                ["Sources vérifiables", "Les réponses documentaires citent le document, la page ou la feuille utilisée."],
                ["Calculs déterministes", "Les KPI et données numériques proviennent de fonctions testées, jamais d'une estimation du LLM."],
                ["Actions sensibles protégées", "Publication, envoi externe et suppression requièrent une confirmation explicite."],
              ].map(([title, description]) => (
                <li key={title} className="rounded-lg border border-border bg-surface p-4">
                  <p className="font-medium text-foreground">{title}</p>
                  <p className="mt-1 text-sm text-muted">{description}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="px-4 pb-16 lg:px-6">
          <div className="mx-auto max-w-6xl rounded-2xl bg-primary px-6 py-12 text-center text-white shadow-lifted sm:px-10">
            <h2 className="text-2xl font-semibold tracking-tight sm:text-3xl">
              Prêt à structurer votre intelligence documentaire ?
            </h2>
            <p className="mx-auto mt-3 max-w-xl text-sm text-white/80">
              Créez votre organisation en quelques secondes et commencez avec l&apos;offre Free.
            </p>
            <div className="mt-6 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link href="/register" className={cn(buttonVariants({ variant: "primary", size: "lg" }))}>
                Créer mon espace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/pricing"
                className={cn(buttonVariants({ variant: "secondary", size: "lg" }), "bg-white/10 text-white border-white/20 hover:bg-white/15")}
              >
                Comparer les offres
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-border bg-surface">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-6 text-sm text-muted sm:flex-row lg:px-6">
          <Brand href="/" />
          <p>© {new Date().getFullYear()} SmartWork AI. Tous droits réservés.</p>
        </div>
      </footer>
    </div>
  );
}
