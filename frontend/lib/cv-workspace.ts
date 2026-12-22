import type { CvLanguage, CvSectionKey, Resume, ResumeContent, ResumeDraft } from "@/lib/cv-api";
import { CV_SECTION_KEYS, cvLabels } from "@/lib/cv-templates";

export const CV_LAST_RESUME_STORAGE_KEY = "cv-last-resume";

export function readLastResumeId(storage: Pick<Storage, "getItem"> = window.localStorage): string | null {
  try {
    const value = storage.getItem(CV_LAST_RESUME_STORAGE_KEY);
    return value && value.trim() ? value : null;
  } catch {
    return null;
  }
}

export function rememberResumeId(id: string, storage: Pick<Storage, "setItem"> = window.localStorage): void {
  try {
    storage.setItem(CV_LAST_RESUME_STORAGE_KEY, id);
  } catch {
    // Le stockage local peut être indisponible (navigation privée).
  }
}

export function resolveCvResumeId<T extends { id: string }>(
  summaries: T[],
  requestedId: string | null | undefined,
  storedId: string | null | undefined,
): string | null {
  const ids = new Set(summaries.map((summary) => summary.id));
  if (requestedId && ids.has(requestedId)) return requestedId;
  if (storedId && ids.has(storedId)) return storedId;
  return summaries[0]?.id ?? null;
}

export function toDraft(resume: Resume): ResumeDraft {
  return {
    title: resume.title,
    template_key: resume.template_key,
    accent_color: resume.accent_color,
    font_family: resume.font_family,
    font_size: resume.font_size,
    line_spacing: resume.line_spacing,
    language: resume.language,
    job_description: resume.job_description,
    content: resume.content,
  };
}

export function buildCommentSectionOptions(
  _content: ResumeContent,
  language: CvLanguage,
): { key: string; label: string }[] {
  const labels = cvLabels(language);
  return CV_SECTION_KEYS.map((key: CvSectionKey) => ({
    key,
    label:
      key === "summary"
        ? labels.profile
        : key === "custom_sections"
          ? language === "en"
            ? "Custom sections"
            : "Sections personnalisées"
          : labels[key] ?? key,
  }));
}
