"use client";

import { ResumePreview } from "@/components/cv/resume-preview";
import type { CvTemplateKey } from "@/lib/cv-api";
import { SAMPLE_RESUME_CONTENT } from "@/lib/cv-sample";

type TemplateThumbnailProps = {
  templateKey: CvTemplateKey;
  accentColor: string;
  fontFamily: "helvetica" | "georgia" | "calibri";
};

export function TemplateThumbnail({
  templateKey,
  accentColor,
  fontFamily,
}: TemplateThumbnailProps) {
  return (
    <div
      className="relative aspect-[210/297] w-full select-none overflow-hidden rounded-md border border-border bg-white"
      aria-hidden
    >
      <div className="pointer-events-none absolute inset-x-0 top-0 origin-top-left">
        <ResumePreview
          content={SAMPLE_RESUME_CONTENT}
          templateKey={templateKey}
          accentColor={accentColor}
          fontFamily={fontFamily}
          language="fr"
          decorative
        />
      </div>
    </div>
  );
}
