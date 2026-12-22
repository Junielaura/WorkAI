"use client";

import { useCallback, useEffect, useState } from "react";
import Image from "next/image";
import {
  type PublicResume,
  cvApi,
  type Resume,
  type ResumeContent,
} from "@/lib/cv-api";
import { cn, formatDate } from "@/lib/utils";
import { ResumePreview } from "@/components/cv/resume-preview";
import { GripVertical } from "lucide-react";

type PublicPageProps = {
  params: { token: string };
};

export default function PublicCvPage({ params }: PublicPageProps) {
  const [resume, setResume] = useState<PublicResume | null>(null);
  const [photoUrl, setPhotoUrl] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const token = params.token;

  const loadResume = useCallback(async () => {
    try {
      const data = await cvApi.publicResume(token);
      setResume(data);
      if (data.has_photo) {
        const blob = await cvApi.publicResumePhotoBlob(token);
        const url = URL.createObjectURL(blob);
        setPhotoUrl(url);
      }
    } catch (err) {
      setError("CV introuvable ou expiré.");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadResume();
  }, [token]);

  if (loading) {
    return (
      <div className="min-h-[40vh] flex items-center justify-center text-sm text-muted">
        Chargement du CV…
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-[40vh] flex items-center justify-center text-sm text-danger">
        {error}
      </div>
    );
  }

  if (!resume) {
    return (
      <div className="min-h-[40vh] flex items-center justify-center text-sm text-danger">
        CV introuvable.
      </div>
    );
  }

  const basicsName = `${resume.content.basics.first_name} ${resume.content.basics.last_name}`.trim() || "Nom Prénom";

  return (
    <div className="min-h-screen bg-background/80 backdrop-blur-sm">
      <div className="max-w-2xl mx-auto mt-8">
        <div className="rounded-2xl bg-white p-6 md:p-8 shadow-2xl">
          <div className="flex items-center justify-between mb-6">
            <h1 className="text-2xl font-semibold text-foreground">
              {resume.title}
            </h1>
            <span className="text-sm text-muted">
              {basicsName}
            </span>
          </div>

          {resume.has_photo && photoUrl ? (
            <Image
              src={photoUrl}
              alt="Photo de profil"
              width={120}
              height={120}
              className="rounded-full object-cover mb-4"
              style={{ border: "4px solid white" }}
            />
          ) : null}

          <ResumePreview
            content={resume.content}
            templateKey={resume.template_key}
            accentColor={resume.accent_color}
            fontFamily={resume.font_family}
            font_size={resume.font_size}
            line_spacing={resume.line_spacing}
            language={resume.language}
            decorative={false}
          />

          <div className="mt-6 pt-6 border-t border-border">
            <p className="text-sm text-muted">
              Partagé le {formatDate(resume.updated_at)}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}