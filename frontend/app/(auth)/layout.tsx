import { CheckCircle2 } from "lucide-react";
import Link from "next/link";

import { Brand } from "@/components/brand";

const highlights = [
  "Réponses documentaires sourcées",
  "Calculs déterministes et vérifiables",
  "Permissions serveur par organisation",
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between bg-primary p-10 text-white lg:flex">
        <div className="absolute inset-0 opacity-20 [background-image:radial-gradient(circle_at_20%_20%,rgb(var(--sw-blue)),transparent_45%),radial-gradient(circle_at_80%_70%,rgb(var(--sw-violet)),transparent_40%)]" />
        <div className="relative">
          <Link href="/" className="inline-flex items-center gap-2.5">
            <span className="grid h-9 w-9 place-items-center rounded-xl bg-white/15">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" aria-hidden="true">
                <path d="M12 3l1.9 4.6L18.5 9l-4.6 1.9L12 15.5l-1.9-4.6L5.5 9l4.6-1.4L12 3z" fill="currentColor" />
                <circle cx="17.5" cy="16.5" r="2" fill="rgb(var(--sw-teal))" />
              </svg>
            </span>
            <span className="font-semibold">SmartWork AI</span>
          </Link>
        </div>
        <div className="relative max-w-md">
          <h2 className="text-3xl font-semibold leading-tight">
            L&apos;intelligence documentaire qui reste vérifiable.
          </h2>
          <p className="mt-3 text-sm text-white/75">
            Centralisez, interrogez et transformez vos documents en livrables professionnels, sans
            jamais perdre la trace de vos sources.
          </p>
          <ul className="mt-8 space-y-3">
            {highlights.map((item) => (
              <li key={item} className="flex items-center gap-3 text-sm text-white/90">
                <CheckCircle2 className="h-4 w-4 text-teal" />
                {item}
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-white/50">© {new Date().getFullYear()} SmartWork AI</p>
      </div>

      <div className="flex flex-col">
        <div className="flex items-center justify-between px-6 py-5 lg:justify-end">
          <div className="lg:hidden">
            <Brand />
          </div>
          <Link href="/" className="text-sm text-muted hover:text-foreground">
            Retour au site
          </Link>
        </div>
        <div className="flex flex-1 items-center justify-center px-6 pb-12">
          <div className="w-full max-w-sm">{children}</div>
        </div>
      </div>
    </div>
  );
}
