"use client";

import { useEffect, useRef } from "react";

import { cvApi } from "@/lib/cv-api";

export default function LinkedInCallbackPage() {
  const handled = useRef(false);

  useEffect(() => {
    if (handled.current) return;
    handled.current = true;
    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const redirectUri = params.get("redirect_uri");
    if (!code) {
      window.location.replace("/cv");
      return;
    }
    void (async () => {
      try {
        const result = await cvApi.linkedinCallback(code, redirectUri ?? undefined);
        window.localStorage.setItem("cv-linkedin-import", JSON.stringify(result));
      } catch {
        // Le callback échoue silencieusement : on renvoie vers l'éditeur.
      }
      window.location.replace("/cv");
    })();
  }, []);

  return (
    <div className="flex min-h-[40vh] items-center justify-center text-sm text-muted">
      Connexion LinkedIn…
    </div>
  );
}
