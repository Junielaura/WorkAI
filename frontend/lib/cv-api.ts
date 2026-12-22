import { API_URL, ApiError, authenticatedBlob, request, requestForm } from "@/lib/api";

export type CvTemplateKey =
  | "classic"
  | "professional"
  | "simple"
  | "elegant"
  | "luxe"
  | "vertical"
  | "circular"
  | "metro"
  | "horizontal"
  | "modern"
  | "informel"
  | "chrono";
export type CvTemplateFamily = "classic" | "sidebar" | "banner" | "timeline";
export type CvFont = "helvetica" | "georgia" | "calibri";
export type CvLanguage = "fr" | "en";
export type CvStatus = "draft" | "complete";
export type CvExportFormat = "pdf" | "docx";

export type ResumeBasics = {
  first_name: string;
  last_name: string;
  headline: string;
  email: string;
  phone: string;
  address: string;
  city: string;
  departement: string;
  region: string;
  country: string;
  linkedin_url: string;
  website: string;
  birth_date: string | null;
  birth_place: string;
  nationality: string;
  driving_license: string;
  marital_status: string;
};

export type ResumeExperience = {
  title: string;
  company: string;
  location: string;
  start_date: string | null;
  end_date: string | null;
  current: boolean;
  description: string;
  achievements: string[];
};

export type ResumeEducation = {
  degree: string;
  school: string;
  location: string;
  start_date: string | null;
  end_date: string | null;
  current: boolean;
  description: string;
};

export type ResumeSkill = {
  name: string;
  level: number | null;
  category: string;
};

export type ResumeLanguage = {
  name: string;
  level: string;
};

export type ResumeCertification = {
  name: string;
  issuer: string;
  date: string | null;
  url: string;
};

export type ResumeInterest = {
  name: string;
};

export type ResumeCustomSectionItem = {
  title: string;
  subtitle: string;
  date: string;
  description: string;
};

export type ResumeCustomSection = {
  title: string;
  items: ResumeCustomSectionItem[];
};

export type CvSectionKey =
  | "summary"
  | "experiences"
  | "education"
  | "skills"
  | "languages"
  | "certifications"
  | "interests"
  | "qualities"
  | "custom_sections";

export type ResumeContent = {
  basics: ResumeBasics;
  summary: string;
  experiences: ResumeExperience[];
  education: ResumeEducation[];
  skills: ResumeSkill[];
  languages: ResumeLanguage[];
  certifications: ResumeCertification[];
  interests: ResumeInterest[];
  custom_sections: ResumeCustomSection[];
  qualities: string[];
  section_order: CvSectionKey[];
  hidden_sections: CvSectionKey[];
};

export type Resume = {
  id: string;
  title: string;
  template_key: CvTemplateKey;
  accent_color: string;
  font_family: CvFont;
  font_size: number;
  line_spacing: number;
  language: CvLanguage;
  job_description: string;
  status: CvStatus;
  has_photo: boolean;
  content: ResumeContent;
  created_at: string;
  updated_at: string;
};

export type ResumeSummary = {
  id: string;
  title: string;
  template_key: CvTemplateKey;
  accent_color: string;
  status: CvStatus;
  has_photo: boolean;
  updated_at: string;
};

export type CvTemplate = {
  key: CvTemplateKey;
  name: string;
  description: string;
  family: CvTemplateFamily;
  default_accent: string;
  default_font: CvFont;
  supports_photo: boolean;
  circular_photo: boolean;
};

export type CvImportResult = {
  content: ResumeContent;
  warnings: string[];
  photo_base64: string | null;
  photo_extension: string | null;
};

export type LinkedInImportResult = {
  mode: "pdf_required";
  instructions: string;
};

export type ResumeDraft = {
  title: string;
  template_key: CvTemplateKey;
  accent_color: string;
  font_family: CvFont;
  font_size: number;
  line_spacing: number;
  language: CvLanguage;
  job_description: string;
  content: ResumeContent;
};

export type ResumeCreatePayload = Partial<ResumeDraft> & { content?: ResumeContent };
export type ResumePatchPayload = Partial<ResumeDraft>;

export type AiSuggestKind =
  | "summary"
  | "headline"
  | "experience_description"
  | "achievements"
  | "cover_letter"
  | "variants"
  | "experience_full";

export type AiSuggestPayload = {
  kind: AiSuggestKind;
  language: "fr" | "en";
  current_text?: string;
  context?: Record<string, unknown>;
  resume_id?: string;
};

export type AiSuggestResult = {
  text: string;
  provider: string;
  model: string;
  variants?: string[];
  description?: string;
  achievements?: string[];
  warnings?: string[];
};

export type TranslateResult = {
  content: ResumeContent;
  provider: string;
  model: string;
};

export type AnalysisCheck = {
  id: string;
  label: string;
  status: "pass" | "warn" | "fail";
  weight: number;
  detail: string;
  suggestion: string;
};

export type KeywordMatch = {
  matched: string[];
  missing: string[];
  coverage: number;
};

export type SpellingIssue = {
  word: string;
  suggestion: string;
  context: string;
};

export type AnalysisResult = {
  ats_score: number;
  job_match_score: number | null;
  checks: AnalysisCheck[];
  keywords: KeywordMatch | null;
  action_verbs: string[];
  weak_verbs: string[];
  quantified_count: number;
  quantified_ratio: number;
  date_issues: string[];
  missing_fields: string[];
  word_count: number;
  page_estimate: number;
  spelling_issues: SpellingIssue[];
  top_fixes: string[];
};

export type AnalysisRequest = {
  content: ResumeContent;
  job_description?: string;
  language?: CvLanguage;
};

export type RewriteChange = {
  field: string;
  label: string;
  before: string;
  after: string;
};

export type RewriteRequest = {
  job_description?: string;
  sections?: string[] | null;
};

export type RewriteResult = {
  content: ResumeContent;
  changes: RewriteChange[];
  warnings: string[];
  provider: string;
  model: string;
};

export type CoachMessage = {
  role: "user" | "assistant";
  content: string;
};

export type CoachPayload = {
  messages: CoachMessage[];
  resume_id?: string | null;
  job_description?: string;
  language?: CvLanguage;
};

export type CoachResult = {
  reply: string;
  provider: string;
  model: string;
};

export type ResumeSnapshot = {
  title: string;
  template_key: CvTemplateKey;
  accent_color: string;
  font_family: CvFont;
  font_size: number;
  line_spacing: number;
  language: CvLanguage;
  job_description: string;
  content: ResumeContent;
  status: CvStatus;
};

export type ResumeVersionSummary = {
  id: string;
  label: string;
  source: string;
  created_at: string;
};

export type ResumeVersion = ResumeVersionSummary & {
  snapshot: ResumeSnapshot;
};

export type ShareState = {
  enabled: boolean;
  token: string | null;
};

export type PublicResume = {
  title: string;
  template_key: CvTemplateKey;
  accent_color: string;
  font_family: CvFont;
  font_size: number;
  line_spacing: number;
  language: CvLanguage;
  content: ResumeContent;
  has_photo: boolean;
  updated_at: string;
};

export type ResumeComment = {
  id: string;
  resume_id: string;
  author_id: string;
  author_name: string;
  section_key: string;
  body: string;
  resolved: boolean;
  created_at: string;
  updated_at: string;
};

export type ResumeCommentCreatePayload = {
  section_key: string;
  body: string;
};

export type ResumeCommentUpdatePayload = {
  body?: string | null;
  resolved?: boolean | null;
};

export type ResumeCollaborator = {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
};

export type CollaboratorRole = "editor" | "viewer";

export type ResumeCollaboratorCreatePayload = {
  email: string;
  role?: CollaboratorRole;
};

export type LinkedInAuthorizeResult = {
  configured: boolean;
  authorize_url: string | null;
};

export const cvApi = {
  templates(): Promise<CvTemplate[]> {
    return request<CvTemplate[]>("/api/v1/cv/templates");
  },
  list(): Promise<ResumeSummary[]> {
    return request<ResumeSummary[]>("/api/v1/cv/resumes");
  },
  get(id: string): Promise<Resume> {
    return request<Resume>(`/api/v1/cv/resumes/${id}`);
  },
  create(payload: ResumeCreatePayload): Promise<Resume> {
    return request<Resume>("/api/v1/cv/resumes", { method: "POST", body: payload });
  },
  update(id: string, payload: ResumePatchPayload): Promise<Resume> {
    return request<Resume>(`/api/v1/cv/resumes/${id}`, { method: "PATCH", body: payload });
  },
  remove(id: string): Promise<void> {
    return request<void>(`/api/v1/cv/resumes/${id}`, { method: "DELETE" });
  },
  duplicate(id: string): Promise<Resume> {
    return request<Resume>(`/api/v1/cv/resumes/${id}/duplicate`, { method: "POST" });
  },
  removePhoto(id: string): Promise<Resume> {
    return request<Resume>(`/api/v1/cv/resumes/${id}/photo`, { method: "DELETE" });
  },
  suggestAi(payload: AiSuggestPayload): Promise<AiSuggestResult> {
    return request<AiSuggestResult>("/api/v1/cv/ai/suggest", {
      method: "POST",
      body: payload,
    });
  },
  translate(id: string, target: CvLanguage): Promise<TranslateResult> {
    return request<TranslateResult>(`/api/v1/cv/resumes/${id}/translate`, {
      method: "POST",
      body: { target_language: target },
    });
  },
  analyze(payload: AnalysisRequest): Promise<AnalysisResult> {
    return request<AnalysisResult>("/api/v1/cv/analysis", {
      method: "POST",
      body: payload,
    });
  },
  rewrite(id: string, payload: RewriteRequest): Promise<RewriteResult> {
    return request<RewriteResult>(`/api/v1/cv/resumes/${id}/rewrite`, {
      method: "POST",
      body: payload,
    });
  },
  coach(payload: CoachPayload): Promise<CoachResult> {
    return request<CoachResult>("/api/v1/cv/ai/coach", {
      method: "POST",
      body: payload,
    });
  },
  listVersions(id: string): Promise<ResumeVersionSummary[]> {
    return request<ResumeVersionSummary[]>(`/api/v1/cv/resumes/${id}/versions`);
  },
  createVersion(id: string, label: string): Promise<ResumeVersion> {
    return request<ResumeVersion>(`/api/v1/cv/resumes/${id}/versions`, {
      method: "POST",
      body: { label },
    });
  },
  getVersion(id: string, versionId: string): Promise<ResumeVersion> {
    return request<ResumeVersion>(
      `/api/v1/cv/resumes/${id}/versions/${versionId}`,
    );
  },
  restoreVersion(id: string, versionId: string): Promise<Resume> {
    return request<Resume>(
      `/api/v1/cv/resumes/${id}/versions/${versionId}/restore`,
      { method: "POST" },
    );
  },
  deleteVersion(id: string, versionId: string): Promise<void> {
    return request<void>(`/api/v1/cv/resumes/${id}/versions/${versionId}`, {
      method: "DELETE",
    });
  },
  getShare(id: string): Promise<ShareState> {
    return request<ShareState>(`/api/v1/cv/resumes/${id}/share`);
  },
  enableShare(id: string): Promise<ShareState> {
    return request<ShareState>(`/api/v1/cv/resumes/${id}/share`, {
      method: "POST",
    });
  },
  disableShare(id: string): Promise<void> {
    return request<void>(`/api/v1/cv/resumes/${id}/share`, {
      method: "DELETE",
    });
  },
  publicResume(token: string): Promise<PublicResume> {
    return request<PublicResume>(`/api/v1/cv/public/${token}`, { auth: false });
  },
  async publicResumePhotoBlob(token: string): Promise<Blob> {
    const response = await fetch(`${API_URL}/api/v1/cv/public/${token}/photo`);
    if (!response.ok) {
      throw new ApiError(response.status, "download_failed", "Photo introuvable");
    }
    return response.blob();
  },
  listComments(id: string): Promise<ResumeComment[]> {
    return request<ResumeComment[]>(`/api/v1/cv/resumes/${id}/comments`);
  },
  createComment(
    id: string,
    payload: ResumeCommentCreatePayload,
  ): Promise<ResumeComment> {
    return request<ResumeComment>(`/api/v1/cv/resumes/${id}/comments`, {
      method: "POST",
      body: payload,
    });
  },
  updateComment(
    commentId: string,
    payload: ResumeCommentUpdatePayload,
  ): Promise<ResumeComment> {
    return request<ResumeComment>(`/api/v1/cv/comments/${commentId}`, {
      method: "PATCH",
      body: payload,
    });
  },
  deleteComment(commentId: string): Promise<void> {
    return request<void>(`/api/v1/cv/comments/${commentId}`, {
      method: "DELETE",
    });
  },
  listCollaborators(id: string): Promise<ResumeCollaborator[]> {
    return request<ResumeCollaborator[]>(
      `/api/v1/cv/resumes/${id}/collaborators`,
    );
  },
  addCollaborator(
    id: string,
    payload: ResumeCollaboratorCreatePayload,
  ): Promise<ResumeCollaborator> {
    return request<ResumeCollaborator>(
      `/api/v1/cv/resumes/${id}/collaborators`,
      { method: "POST", body: payload },
    );
  },
  removeCollaborator(id: string, userId: string): Promise<void> {
    return request<void>(
      `/api/v1/cv/resumes/${id}/collaborators/${userId}`,
      { method: "DELETE" },
    );
  },
  linkedinAuthorize(): Promise<LinkedInAuthorizeResult> {
    return request<LinkedInAuthorizeResult>(
      "/api/v1/cv/import/linkedin/authorize",
    );
  },
  linkedinCallback(
    code: string,
    redirectUri?: string,
  ): Promise<CvImportResult> {
    return request<CvImportResult>("/api/v1/cv/import/linkedin/callback", {
      method: "POST",
      body: { code, redirect_uri: redirectUri ?? null },
    });
  },
};

export function uploadResumePhoto(id: string, file: File): Promise<Resume> {
  const form = new FormData();
  form.append("file", file);
  return requestForm<Resume>(`/api/v1/cv/resumes/${id}/photo`, form);
}

export function resumePhotoBlob(id: string): Promise<Blob> {
  return authenticatedBlob(`/api/v1/cv/resumes/${id}/photo`);
}

export function exportResumeBlob(id: string, format: CvExportFormat): Promise<Blob> {
  return authenticatedBlob(`/api/v1/cv/resumes/${id}/export?format=${format}`);
}

export function importResumeFile(file: File): Promise<CvImportResult> {
  const form = new FormData();
  form.append("file", file);
  return requestForm<CvImportResult>("/api/v1/cv/import", form);
}

export function importLinkedInProfile(url: string): Promise<LinkedInImportResult> {
  return request<LinkedInImportResult>("/api/v1/cv/import/linkedin", {
    method: "POST",
    body: { url },
  });
}
