import { authenticatedBlob, request } from "@/lib/api";
import type { CvExportFormat, CvLanguage } from "@/lib/cv-api";

export type CoverLetter = {
  id: string;
  title: string;
  recipient_name: string;
  recipient_company: string;
  recipient_address: string;
  job_title: string;
  city: string;
  body: string;
  resume_id: string | null;
  template_key: string;
  accent_color: string;
  font_family: string;
  font_size: number;
  line_spacing: number;
  language: CvLanguage;
  status: string;
  created_at: string;
  updated_at: string;
};

export type CoverLetterSummary = {
  id: string;
  title: string;
  job_title: string;
  updated_at: string;
};

export type CoverLetterDraft = {
  title: string;
  recipient_name: string;
  recipient_company: string;
  recipient_address: string;
  job_title: string;
  city: string;
  body: string;
  resume_id: string | null;
  language: CvLanguage;
};

export type CoverLetterCreatePayload = Omit<Partial<CoverLetterDraft>, "language">;
export type CoverLetterPatchPayload = Partial<CoverLetterDraft>;

export const coverLettersApi = {
  list(): Promise<CoverLetterSummary[]> {
    return request<CoverLetterSummary[]>("/api/v1/cv/cover-letters");
  },
  get(id: string): Promise<CoverLetter> {
    return request<CoverLetter>(`/api/v1/cv/cover-letters/${id}`);
  },
  create(payload: CoverLetterCreatePayload): Promise<CoverLetter> {
    // Ne pas envoyer `language` : le backend l'hérite du CV lié à la création.
    return request<CoverLetter>("/api/v1/cv/cover-letters", {
      method: "POST",
      body: payload,
    });
  },
  update(id: string, payload: CoverLetterPatchPayload): Promise<CoverLetter> {
    return request<CoverLetter>(`/api/v1/cv/cover-letters/${id}`, {
      method: "PATCH",
      body: payload,
    });
  },
  remove(id: string): Promise<void> {
    return request<void>(`/api/v1/cv/cover-letters/${id}`, { method: "DELETE" });
  },
  duplicate(id: string): Promise<CoverLetter> {
    return request<CoverLetter>(`/api/v1/cv/cover-letters/${id}/duplicate`, {
      method: "POST",
    });
  },
  exportBlob(id: string, format: CvExportFormat): Promise<Blob> {
    return authenticatedBlob(`/api/v1/cv/cover-letters/${id}/export?format=${format}`);
  },
};
