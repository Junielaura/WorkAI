"use client";

import { Loader2, Upload } from "lucide-react";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";

import { CvWorkspacePage } from "@/components/cv/cv-workspace-header";
import { ResumePreview } from "@/components/cv/resume-preview";
import { Alert, Button, Card, CardContent, CardDescription, CardHeader, CardTitle, Input, Label } from "@/components/ui";
import { ApiError } from "@/lib/api";
import {
  cvApi,
  importResumeFile,
  uploadResumePhoto,
  type CvImportResult,
  type Resume,
  type ResumeBasics,
  type ResumeContent,
} from "@/lib/cv-api";
import { suggestResumeTitle } from "@/lib/cv-templates";
import { rememberResumeId } from "@/lib/cv-workspace";
import { cn } from "@/lib/utils";

function messageFor(error: unknown, fallback: string): string {
  if (error instanceof ApiError) return error.message || fallback;
  return fallback;
}

type ParsedPhoto = { base64: string; extension: string };

function Field({
  label,
  className,
  children,
}: {
  label: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <div className={cn("space-y-1", className)}>
      <Label>{label}</Label>
      {children}
    </div>
  );
}

export default function CvImportPage() {
  return (
    <CvWorkspacePage
      title="Importer un CV"
      description="Importez un PDF, un fichier Word ou une image pour préremplir un CV éditable."
    >
      {(workspace) => (
        <ImportWizard key={workspace.resume!.id} resume={workspace.resume!} />
      )}
    </CvWorkspacePage>
  );
}

function ImportWizard({ resume }: { resume: Resume }) {
  const router = useRouter();
  const importInputRef = useRef<HTMLInputElement>(null);
  const [step, setStep] = useState<"drop" | "extracting" | "review">("drop");
  const [parsedContent, setParsedContent] = useState<ResumeContent | null>(null);
  const [parsedPhoto, setParsedPhoto] = useState<ParsedPhoto | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [dragActive, setDragActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startExtraction(file: File) {
    setBusy(true);
    setError(null);
    setStep("extracting");
    try {
      const result: CvImportResult = await importResumeFile(file);
      setParsedContent(result.content);
      setParsedPhoto(
        result.photo_base64 && result.photo_extension
          ? { base64: result.photo_base64, extension: result.photo_extension }
          : null,
      );
      setWarnings(result.warnings);
      setStep("review");
    } catch (caught) {
      setStep("drop");
      setError(
        messageFor(caught, "Import impossible. Le fichier doit être un PDF, Word (.doc/.docx) ou image."),
      );
    } finally {
      setBusy(false);
    }
  }

  function updateBasics(patch: Partial<ResumeBasics>) {
    setParsedContent((current) =>
      current ? { ...current, basics: { ...current.basics, ...patch } } : current,
    );
  }

  function reset() {
    setStep("drop");
    setParsedContent(null);
    setParsedPhoto(null);
    setWarnings([]);
    setError(null);
  }

  async function uploadPhoto(resumeId: string) {
    if (!parsedPhoto) return;
    try {
      const binary = atob(parsedPhoto.base64);
      const bytes = new Uint8Array(binary.length);
      for (let index = 0; index < binary.length; index += 1) {
        bytes[index] = binary.charCodeAt(index);
      }
      const extension = parsedPhoto.extension.replace(/^\./, "").toLowerCase();
      const mime =
        extension === "jpg" || extension === "jpeg"
          ? "image/jpeg"
          : `image/${extension || "png"}`;
      const file = new File([bytes], `photo.${extension || "png"}`, { type: mime });
      await uploadResumePhoto(resumeId, file);
    } catch {
      // La photo est optionnelle : le CV reste importé même si l'upload échoue.
    }
  }

  async function generate(mode: "new" | "replace") {
    if (!parsedContent || busy) return;
    setBusy(true);
    setError(null);
    try {
      let target: Resume;
      if (mode === "replace") {
        target = await cvApi.update(resume.id, { content: parsedContent });
      } else {
        target = await cvApi.create({
          title: suggestResumeTitle(parsedContent),
          template_key: resume.template_key,
          accent_color: resume.accent_color,
          font_family: resume.font_family,
          font_size: resume.font_size,
          line_spacing: resume.line_spacing,
          language: resume.language,
          content: parsedContent,
        });
      }
      await uploadPhoto(target.id);
      rememberResumeId(target.id);
      router.push(`/cv?resume=${encodeURIComponent(target.id)}`);
    } catch (caught) {
      setError(messageFor(caught, "Import impossible."));
    } finally {
      setBusy(false);
    }
  }

  const photoDataUrl = parsedPhoto
    ? `data:image/${parsedPhoto.extension === "jpg" ? "jpeg" : parsedPhoto.extension};base64,${parsedPhoto.base64}`
    : null;

  return (
    <Card>
      <CardHeader>
        <CardTitle>Importer un CV existant</CardTitle>
        <CardDescription>
          Repartez d&apos;un PDF ou Word (.doc/.docx) pour préremplir votre CV éditable.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {error ? <Alert variant="danger">{error}</Alert> : null}

        {step === "drop" ? (
          <div className="space-y-2">
            <div
              data-testid="import-dropzone"
              onClick={() => {
                if (!busy) importInputRef.current?.click();
              }}
              onDragOver={(event) => {
                event.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragActive(false);
                const file = event.dataTransfer.files?.[0];
                if (file) void startExtraction(file);
              }}
              className={cn(
                "rounded-lg border-2 border-dashed p-6 text-center transition-colors",
                dragActive ? "border-blue bg-blue/5" : "border-border",
              )}
            >
              <p className="text-sm font-medium text-foreground">
                Déposez votre fichier ici, ou cliquez pour choisir
              </p>
              <p className="mt-1 text-xs text-muted">
                PDF, Word (.doc/.docx) ou image (.png/.jpg/.jpeg), 20 Mo maximum.
              </p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => importInputRef.current?.click()}
                disabled={busy}
              >
                <Upload className="h-4 w-4" />
                Choisir un fichier
              </Button>
            </div>
            <Input
              ref={importInputRef}
              aria-label="Fichier CV à importer"
              type="file"
              accept=".pdf,.doc,.docx,.png,.jpg,.jpeg"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                event.target.value = "";
                if (file) void startExtraction(file);
              }}
              disabled={busy}
            />
          </div>
        ) : null}

        {step === "extracting" ? (
          <div className="flex items-center gap-2 py-6 text-sm text-muted">
            <Loader2 className="h-4 w-4 animate-spin" />
            Extraction des informations et reconnaissance des rubriques…
          </div>
        ) : null}

        {step === "review" && parsedContent ? (
          <div className="space-y-4">
            {photoDataUrl ? (
              <div className="flex items-center gap-3">
                <Image
                  src={photoDataUrl}
                  alt="Photo détectée"
                  width={64}
                  height={64}
                  unoptimized
                  className="h-16 w-16 rounded-full object-cover"
                />
                <p className="text-xs text-muted">Photo détectée dans le fichier importé.</p>
              </div>
            ) : null}
            <p className="text-sm font-medium text-foreground">Vérifiez les informations extraites</p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Prénom">
                <Input
                  aria-label="Prénom"
                  value={parsedContent.basics.first_name}
                  onChange={(event) => updateBasics({ first_name: event.target.value })}
                />
              </Field>
              <Field label="Nom">
                <Input
                  aria-label="Nom"
                  value={parsedContent.basics.last_name}
                  onChange={(event) => updateBasics({ last_name: event.target.value })}
                />
              </Field>
              <Field label="Titre professionnel" className="sm:col-span-2">
                <Input
                  value={parsedContent.basics.headline}
                  onChange={(event) => updateBasics({ headline: event.target.value })}
                />
              </Field>
              <Field label="Email">
                <Input
                  type="email"
                  value={parsedContent.basics.email}
                  onChange={(event) => updateBasics({ email: event.target.value })}
                />
              </Field>
              <Field label="Téléphone">
                <Input
                  value={parsedContent.basics.phone}
                  onChange={(event) => updateBasics({ phone: event.target.value })}
                />
              </Field>
              <Field label="Ville">
                <Input
                  value={parsedContent.basics.city}
                  onChange={(event) => updateBasics({ city: event.target.value })}
                />
              </Field>
            </div>
            <Field label="Accroche">
              <Input
                aria-label="Accroche"
                value={parsedContent.summary}
                onChange={(event) =>
                  setParsedContent((current) =>
                    current ? { ...current, summary: event.target.value } : current,
                  )
                }
              />
            </Field>
            {(
              [
                ["Expériences", parsedContent.experiences.length],
                ["Formation", parsedContent.education.length],
                ["Compétences", parsedContent.skills.length],
                ["Langues", parsedContent.languages.length],
                ["Certifications", parsedContent.certifications.length],
                ["Centres d'intérêt", parsedContent.interests.length],
                ["Qualités", parsedContent.qualities.length],
                ["Sections personnalisées", parsedContent.custom_sections.length],
              ] as [string, number][]
            )
              .filter(([, count]) => count > 0)
              .map(([label, count]) => (
                <p key={label} className="text-xs text-muted">
                  {label} : {count}
                </p>
              ))}
            <div className="max-h-[420px] overflow-auto rounded-md bg-slate-100 p-3">
              <ResumePreview
                content={parsedContent}
                templateKey={resume.template_key}
                accentColor={resume.accent_color}
                fontFamily={resume.font_family}
                font_size={resume.font_size}
                line_spacing={resume.line_spacing}
                language={resume.language}
                photoUrl={photoDataUrl}
                decorative
              />
            </div>
            {warnings.length > 0 ? (
              <Alert variant="warning" title="Import partiel">
                Certaines informations n&apos;ont pas été détectées :
                <ul className="mt-1 list-disc pl-4">
                  {warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </Alert>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button variant="ghost" size="sm" onClick={reset} disabled={busy}>
                Annuler
              </Button>
              {resume ? (
                <>
                  <Button
                    variant="navy"
                    size="sm"
                    onClick={() => void generate("replace")}
                    disabled={busy}
                  >
                    {busy ? "Génération…" : "Remplacer le CV courant"}
                  </Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => void generate("new")}
                    disabled={busy}
                  >
                    Créer un nouveau CV
                  </Button>
                </>
              ) : (
                <Button size="sm" onClick={() => void generate("new")} disabled={busy}>
                  Générer le CV
                </Button>
              )}
            </div>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
