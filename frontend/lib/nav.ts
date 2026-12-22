import {
  Activity,
  BarChart3,
  BookOpen,
  Bot,
  Brain,
  Clock,
  FileBarChart,
  FileOutput,
  FileText,
  FileUser,
  LayoutDashboard,
  ImagePlus,
  ListChecks,
  Linkedin,
  Mail,
  MessageCircle,
  Plug,
  Settings,
  ShieldCheck,
  Store,
  Users,
  Users2, // fallback if Users not exist
  Wand2,
  Workflow,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";

export type NavItem = {
  label: string;
  href: string;
  icon?: LucideIcon;
  submenu?: NavItem[];
  soon?: boolean;
};

export const workspaceNav: NavItem[] = [
  { label: "Vue d'ensemble", href: "/dashboard", icon: LayoutDashboard },
  { label: "Documents", href: "/documents", icon: FileText },
  { label: "Assistant IA", href: "/assistant", icon: Bot },
  { label: "Copilot", href: "/copilot", icon: Wand2 },
  { label: "Livrables", href: "/deliverables", icon: FileOutput },
  {
    label: "Mon CV",
    href: "/cv",
    icon: FileUser,
    submenu: [
      { label: "Accueil", href: "/cv", icon: FileUser },
      { label: "Analyse ATS", href: "/cv/analysis", icon: FileUser },
      { label: "Matching Offre", href: "/cv/job-match", icon: FileUser },
      { label: "Suggestions IA", href: "/cv/suggestions", icon: FileUser },
      { label: "Historique", href: "/cv/history", icon: FileUser },
      { label: "Partage public", href: "/cv/share", icon: FileUser },
      { label: "Commentaires", href: "/cv/comments", icon: FileUser },
      { label: "Collaborateurs", href: "/cv/collaborators", icon: FileUser },
      { label: "Import OCR", href: "/cv/import", icon: FileUser },
      { label: "LinkedIn", href: "/cv/linkedin", icon: FileUser },
    ],
  },
  { label: "Lettres de motivation", href: "/cover-letters", icon: Mail },
  { label: "Dashboards", href: "/dashboards", icon: BarChart3 },
  { label: "Rapports", href: "/reports", icon: FileBarChart },
  { label: "Tâches", href: "/tasks", icon: ListChecks },
  { label: "Automations", href: "/automations", icon: Workflow },
  { label: "Knowledge Hub", href: "/knowledge", icon: BookOpen },
  { label: "Intelligence", href: "/intelligence", icon: Brain },
  { label: "Marketplace", href: "/marketplace", icon: Store },
  { label: "Connecteurs", href: "/connectors", icon: Plug },
  { label: "Activité", href: "/activity", icon: Activity },
];

export const accountNav: NavItem[] = [
  { label: "Paramètres", href: "/settings", icon: Settings },
  { label: "Administration", href: "/admin", icon: ShieldCheck },
];
