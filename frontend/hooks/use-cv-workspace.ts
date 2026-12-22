"use client";

import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api";
import { cvApi, type Resume, type ResumeSummary } from "@/lib/cv-api";
import {
  readLastResumeId,
  rememberResumeId,
  resolveCvResumeId,
} from "@/lib/cv-workspace";

export type CvWorkspaceState = {
  summaries: ResumeSummary[];
  resumeId: string | null;
  resume: Resume | null;
  loading: boolean;
  loadingResume: boolean;
  error: string | null;
  selectResume: (id: string) => Promise<Resume | null>;
  refresh: (id?: string) => Promise<Resume | null>;
  applyResume: (next: Resume) => void;
};

function summaryFromResume(resume: Resume): ResumeSummary {
  return {
    id: resume.id,
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    status: resume.status,
    has_photo: resume.has_photo,
    updated_at: resume.updated_at,
  };
}

function errorMessage(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

export function useCvWorkspace(): CvWorkspaceState {
  const router = useRouter();
  const pathname = usePathname();
  const [summaries, setSummaries] = useState<ResumeSummary[]>([]);
  const [resumeId, setResumeId] = useState<string | null>(null);
  const [resume, setResume] = useState<Resume | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingResume, setLoadingResume] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const requestCounter = useRef(0);

  const applyResume = useCallback((next: Resume) => {
    setResume(next);
    setResumeId(next.id);
    setSummaries((prev) => {
      const summary = summaryFromResume(next);
      const exists = prev.some((item) => item.id === next.id);
      return exists
        ? prev.map((item) => (item.id === next.id ? summary : item))
        : [summary, ...prev];
    });
  }, []);

  const loadResume = useCallback(async (id: string) => {
    const token = ++requestCounter.current;
    setLoadingResume(true);
    try {
      const next = await cvApi.get(id);
      if (token !== requestCounter.current) return null;
      applyResume(next);
      rememberResumeId(id);
      setError(null);
      return next;
    } catch (caught) {
      if (token === requestCounter.current) {
        setError(errorMessage(caught, "Impossible de charger ce CV."));
      }
      return null;
    } finally {
      if (token === requestCounter.current) setLoadingResume(false);
    }
  }, [applyResume]);

  const selectResume = useCallback(
    async (id: string) => {
      setResumeId(id);
      rememberResumeId(id);
      router.replace(`${pathname}?resume=${encodeURIComponent(id)}`, { scroll: false });
      return loadResume(id);
    },
    [loadResume, pathname, router],
  );

  const refresh = useCallback(
    async (id?: string) => {
      const target = id ?? resumeId;
      if (!target) return null;
      try {
        const [items, next] = await Promise.all([cvApi.list(), cvApi.get(target)]);
        setSummaries(items);
        applyResume(next);
        return next;
      } catch (caught) {
        setError(errorMessage(caught, "Impossible d'actualiser le CV."));
        return null;
      }
    },
    [applyResume, resumeId],
  );

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      setLoading(true);
      try {
        const items = await cvApi.list();
        if (cancelled) return;
        setSummaries(items);
        const requested =
          typeof window !== "undefined"
            ? new URLSearchParams(window.location.search).get("resume")
            : null;
        const chosen = resolveCvResumeId(items, requested, readLastResumeId());
        setResumeId(chosen);
        setError(null);
        if (chosen) {
          rememberResumeId(chosen);
          setLoadingResume(true);
          try {
            const next = await cvApi.get(chosen);
            if (!cancelled) applyResume(next);
          } catch (caught) {
            if (!cancelled) {
              setError(errorMessage(caught, "Impossible de charger ce CV."));
            }
          } finally {
            if (!cancelled) setLoadingResume(false);
          }
        } else {
          setResume(null);
        }
      } catch (caught) {
        if (!cancelled) {
          setError(errorMessage(caught, "Impossible de charger vos CV."));
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [applyResume]);

  return {
    summaries,
    resumeId,
    resume,
    loading,
    loadingResume,
    error,
    selectResume,
    refresh,
    applyResume,
  };
}
