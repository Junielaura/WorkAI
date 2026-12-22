"use client";

import { Check, Globe, Linkedin, Mail, MapPin, Phone } from "lucide-react";
import Image from "next/image";
import { type ReactNode, Fragment, useEffect, useRef, useState } from "react";

import { RichTextContent } from "@/components/ui/rich-text-content";
import type { CvLanguage, CvSectionKey, CvTemplateKey, ResumeContent } from "@/lib/cv-api";
import { richTextToPlainText } from "@/lib/rich-text";
import {
  SECTION_ZONES,
  cvLabels,
  fontCss,
  formatCvDate,
  formatCvPeriod,
  resolveSectionKeys,
  resumeFullName,
  resumeLocationText,
  resumePersonalItems,
  templateMeta,
} from "@/lib/cv-templates";
import { cn } from "@/lib/utils";

type ResumePreviewProps = {
  content: ResumeContent;
  templateKey: CvTemplateKey;
  accentColor: string;
  fontFamily: "helvetica" | "georgia" | "calibri";
  font_size?: number;
  line_spacing?: number;
  language: CvLanguage;
  photoUrl?: string | null;
  decorative?: boolean;
};

type HeadingVariant = "rule" | "bar" | "plain" | "double";

function Section({
  title,
  accentColor,
  variant,
  children,
}: {
  title: string;
  accentColor: string;
  variant: HeadingVariant;
  children: ReactNode;
}) {
  const headingText = (
    <span className="text-[0.95em] font-bold uppercase tracking-[0.18em]" style={{ color: variant === "plain" ? "#374151" : accentColor }}>
      {title}
    </span>
  );
  if (variant === "double") {
    return (
      <section className="space-y-3">
        <div className="border-b-4 pb-1.5 text-center" style={{ borderColor: "#111827" }}>
          {headingText}
        </div>
        {children}
      </section>
    );
  }
  if (variant === "bar") {
    return (
      <section className="space-y-3">
        <div className="flex items-center gap-2.5">
          <span className="h-3.5 w-3.5 rounded-[3px]" style={{ backgroundColor: accentColor }} />
          {headingText}
        </div>
        {children}
      </section>
    );
  }
  return (
    <section className="space-y-3">
      <div className="flex items-center gap-3">
        <span
          className="h-[3px] w-8 shrink-0 rounded-full"
          style={{ backgroundColor: variant === "plain" ? "#9CA3AF" : accentColor }}
        />
        {headingText}
        <span className="h-px flex-1" style={{ backgroundColor: variant === "plain" ? "#E5E7EB" : `${accentColor}45` }} />
      </div>
      {children}
    </section>
  );
}

function LevelTicks({ level, accentColor, onDark }: { level: number; accentColor: string; onDark?: boolean }) {
  return (
    <span className="inline-flex items-center gap-[3px]" aria-label={`Niveau ${level}/5`}>
      {[1, 2, 3, 4, 5].map((tick) => (
        <span
          key={tick}
          className="h-[3px] w-2.5 rounded-full"
          style={{
            backgroundColor:
              tick <= level ? (onDark ? "#FFFFFF" : accentColor) : onDark ? "rgba(255,255,255,.35)" : "#E5E7EB",
          }}
        />
      ))}
    </span>
  );
}

function ResumePreviewSheet({
  content,
  templateKey,
  accentColor,
  fontFamily,
  font_size = 10,
  line_spacing = 1.15,
  language,
  photoUrl,
  decorative = false,
}: ResumePreviewProps) {
  const meta = templateMeta(templateKey);
  const key = meta.key;
  const family = meta.family;
  const labels = cvLabels(language);
  const name = resumeFullName(content.basics) || "Prénom Nom";
  const personal = resumePersonalItems(content.basics, language);
  const showPhoto = Boolean(photoUrl) && meta.supports_photo;
  const circular = meta.circular_photo || key === "modern";
  const isMetro = key === "metro";
  const onDark = isMetro;
  const headingVariant: HeadingVariant =
    family === "banner" || family === "timeline"
      ? "bar"
      : key === "luxe"
        ? "double"
        : key === "simple"
          ? "plain"
          : "rule";

  const basics = content.basics;
  const location = resumeLocationText(basics);
  const shortUrl = (url: string) => url.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
  const contactRows: { icon: typeof Mail; text: string }[] = [
    basics.email.trim() ? { icon: Mail, text: basics.email.trim() } : null,
    basics.phone.trim() ? { icon: Phone, text: basics.phone.trim() } : null,
    location ? { icon: MapPin, text: location } : null,
    basics.linkedin_url.trim() ? { icon: Linkedin, text: shortUrl(basics.linkedin_url.trim()) } : null,
    basics.website.trim() ? { icon: Globe, text: shortUrl(basics.website.trim()) } : null,
  ].filter((row): row is { icon: typeof Mail; text: string } => row !== null);

  const contactsInline = (light = false, centered = false) =>
    contactRows.length ? (
      <div className={cn("mt-4 flex flex-wrap gap-x-4 gap-y-1.5 text-[0.85em]", light ? "text-white/90" : "text-[#4B5563]", centered && "justify-center")}>
        {contactRows.map((row, index) => (
          <span key={index} className="inline-flex max-w-full items-center gap-1.5">
            <row.icon className="h-[0.95em] w-[0.95em] shrink-0" style={{ color: light ? "#FFFFFF" : accentColor }} />
            <span className="truncate">{row.text}</span>
          </span>
        ))}
      </div>
    ) : null;

  const contactsStack = (light = false) =>
    contactRows.length ? (
      <div className={cn("space-y-1.5 text-[0.85em]", light ? "text-white/90" : "text-[#4B5563]")}>
        {contactRows.map((row, index) => (
          <p key={index} className="flex items-start gap-2">
            <row.icon className="mt-[0.15em] h-[0.95em] w-[0.95em] shrink-0" style={{ color: light ? "#FFFFFF" : accentColor }} />
            <span className="break-words">{row.text}</span>
          </p>
        ))}
      </div>
    ) : null;

  const photo = (sizeClass = "h-[96px] w-[96px]") =>
    showPhoto && photoUrl ? (
      <Image
        src={photoUrl}
        alt="Photo de profil"
        width={96}
        height={96}
        unoptimized
        className={cn(sizeClass, "shrink-0 object-cover", circular ? "rounded-full" : "rounded-md")}
        style={{ boxShadow: `0 0 0 3px ${accentColor}33` }}
      />
    ) : null;

  const profileSec = richTextToPlainText(content.summary).trim() ? (
    <Section title={labels.profile} accentColor={accentColor} variant={headingVariant}>
      <RichTextContent
        value={content.summary}
        className="text-[0.95em] leading-relaxed text-[#374151]"
      />
    </Section>
  ) : null;

  const dateBadge = (text: string) =>
    text ? (
      <span
        className="shrink-0 self-start rounded-full px-2 py-0.5 text-[0.72em] font-semibold uppercase tracking-wider"
        style={{ backgroundColor: `${accentColor}14`, color: accentColor }}
      >
        {text}
      </span>
    ) : null;

  type EntryLike = {
    title: string;
    company: string;
    location: string;
    start_date: string | null;
    end_date: string | null;
    current: boolean;
    description: string;
  };

  const renderEntry = (entry: EntryLike, achievements: string[], showTimelineDot: boolean) => (
    <div className="relative space-y-1">
      {showTimelineDot ? (
        <span
          className="absolute -left-[25px] top-[0.35em] h-2.5 w-2.5 rounded-full ring-4 ring-white"
          style={{ backgroundColor: accentColor }}
        />
      ) : null}
      <div className="flex items-baseline justify-between gap-3">
        <p className="min-w-0 text-[1.02em] leading-snug">
          <span className="font-bold text-[#111827]">{entry.title}</span>
          {entry.company ? (
            <span className="font-semibold" style={{ color: accentColor }}>
              {" "}
              — {entry.company}
            </span>
          ) : null}
        </p>
        {dateBadge(formatCvPeriod(entry.start_date, entry.end_date, entry.current, language))}
      </div>
      {entry.location ? (
        <p className="flex items-center gap-1 text-[0.85em] text-[#9CA3AF]">
          <MapPin className="h-[0.9em] w-[0.9em]" />
          {entry.location}
        </p>
      ) : null}
      {richTextToPlainText(entry.description).trim() ? (
        <RichTextContent
          value={entry.description}
          className="text-[0.92em] leading-relaxed text-[#4B5563]"
        />
      ) : null}
      {achievements.some((a) => a.trim()) ? (
        <ul className="space-y-1 pt-0.5">
          {achievements
            .filter((a) => a.trim())
            .map((achievement, i) => (
              <li key={i} className="flex gap-2 text-[0.92em] leading-relaxed text-[#374151]">
                <span className="mt-[0.45em] h-1.5 w-1.5 shrink-0 rounded-full" style={{ backgroundColor: accentColor }} />
                <span>{achievement}</span>
              </li>
            ))}
        </ul>
      ) : null}
    </div>
  );

  const timeline = family === "timeline";

  const expSec = content.experiences.some((i) => i.title || i.company) ? (
    <Section title={labels.experiences} accentColor={accentColor} variant={headingVariant}>
      <div
        className={cn("space-y-4", timeline && "relative ml-1 border-l-2 pl-5")}
        style={timeline ? { borderColor: `${accentColor}55` } : undefined}
      >
        {content.experiences.map((item, index) =>
          item.title || item.company
            ? <div key={index}>{renderEntry({ ...item, title: item.title || "Poste" }, item.achievements, timeline)}</div>
            : null,
        )}
      </div>
    </Section>
  ) : null;

  const eduSec = content.education.some((i) => i.degree || i.school) ? (
    <Section title={labels.education} accentColor={accentColor} variant={headingVariant}>
      <div
        className={cn("space-y-4", timeline && "relative ml-1 border-l-2 pl-5")}
        style={timeline ? { borderColor: `${accentColor}55` } : undefined}
      >
        {content.education.map((item, index) =>
          item.degree || item.school ? (
            <div key={index}>
              {renderEntry(
                {
                  title: item.degree || "Diplôme",
                  company: item.school,
                  location: item.location,
                  start_date: item.start_date,
                  end_date: item.end_date,
                  current: item.current,
                  description: item.description,
                },
                [],
                timeline,
              )}
            </div>
          ) : null,
        )}
      </div>
    </Section>
  ) : null;

  const skillsSec = content.skills.some((i) => i.name) ? (
    <Section
      title={labels.skills}
      accentColor={onDark ? "#FFFFFF" : accentColor}
      variant={onDark ? "plain" : headingVariant}
    >
      <div className="flex flex-wrap gap-1.5">
        {content.skills
          .filter((i) => i.name)
          .map((item, index) => (
            <span
              key={index}
              className="inline-flex items-center gap-2 rounded-full border px-3 py-1 text-[0.85em]"
              style={{
                borderColor: onDark ? "rgba(255,255,255,.4)" : `${accentColor}45`,
                backgroundColor: onDark ? "rgba(255,255,255,.14)" : `${accentColor}0D`,
                color: onDark ? "#FFFFFF" : "#1F2937",
              }}
            >
              {item.category ? <span className="text-[#6B7280]">{item.category} ·</span> : null}
              <span className="font-medium">{item.name}</span>
              {item.level != null ? (
                <LevelTicks level={item.level} accentColor={accentColor} onDark={onDark} />
              ) : null}
            </span>
          ))}
      </div>
    </Section>
  ) : null;

  const langSec = content.languages.some((i) => i.name) ? (
    <Section
      title={labels.languages}
      accentColor={onDark ? "#FFFFFF" : accentColor}
      variant={onDark ? "plain" : headingVariant}
    >
      <div className={cn("grid gap-x-8 gap-y-1.5", family === "sidebar" ? "grid-cols-1" : "sm:grid-cols-2")}>
        {content.languages
          .filter((i) => i.name)
          .map((item, index) => (
            <div key={index} className="flex items-baseline justify-between gap-3 border-b border-dotted border-[#D1D5DB] pb-1">
              <span className={cn("text-[0.92em] font-medium", onDark ? "text-white" : "text-[#1F2937]")}>{item.name}</span>
              {item.level ? (
                <span className={cn("text-[0.82em] uppercase tracking-wide", onDark ? "text-white/75" : "text-[#9CA3AF]")}>
                  {item.level}
                </span>
              ) : null}
            </div>
          ))}
      </div>
    </Section>
  ) : null;

  const certSec = content.certifications.some((i) => i.name) ? (
    <Section title={labels.certifications} accentColor={accentColor} variant={headingVariant}>
      <ul className="space-y-1.5">
        {content.certifications
          .filter((i) => i.name)
          .map((item, index) => (
            <li key={index} className="flex flex-wrap items-baseline gap-x-2 text-[0.92em] text-[#374151]">
              <span className="font-semibold text-[#111827]">{item.name}</span>
              {item.issuer ? <span className="text-[#6B7280]">— {item.issuer}</span> : null}
              {item.date ? <span className="text-[#9CA3AF]">· {formatCvDate(item.date)}</span> : null}
              {item.url ? <span className="text-[#9CA3AF]">· {shortUrl(item.url)}</span> : null}
            </li>
          ))}
      </ul>
    </Section>
  ) : null;

  const interestsSec = content.interests.some((i) => i.name) ? (
    <Section
      title={labels.interests}
      accentColor={onDark ? "#FFFFFF" : accentColor}
      variant={onDark ? "plain" : headingVariant}
    >
      <p className={cn("text-[0.92em] leading-relaxed", onDark ? "text-white" : "text-[#374151]")}>
        {content.interests.filter((i) => i.name).map((i) => i.name).join(", ")}
      </p>
    </Section>
  ) : null;

  const qualitiesSec = (content.qualities ?? []).some((q) => q.trim()) ? (
    <Section
      title={labels.qualities}
      accentColor={onDark ? "#FFFFFF" : accentColor}
      variant={onDark ? "plain" : headingVariant}
    >
      <div className="flex flex-wrap gap-1.5">
        {(content.qualities ?? [])
          .filter((q) => q.trim())
          .map((quality, index) => (
            <span
              key={index}
              className="inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[0.88em] font-medium"
              style={{
                backgroundColor: onDark ? "rgba(255,255,255,.18)" : `${accentColor}12`,
                color: onDark ? "#FFFFFF" : "#1F2937",
              }}
            >
              <Check className="h-[0.95em] w-[0.95em]" style={{ color: onDark ? "#FFFFFF" : accentColor }} />
              {quality.trim()}
            </span>
          ))}
      </div>
    </Section>
  ) : null;

  const customSecs = content.custom_sections
    .filter((s) => s.title || s.items.some((i) => i.title))
    .map((section, index) => (
      <Section key={index} title={section.title || labels.section} accentColor={accentColor} variant={headingVariant}>
        <div className="space-y-3">
          {section.items
            .filter((i) => i.title || richTextToPlainText(i.description).trim())
            .map((item, itemIndex) => (
              <div key={itemIndex} className="space-y-1">
                <div className="flex items-baseline justify-between gap-3">
                  <p className="text-[0.98em] leading-snug">
                    <span className="font-bold text-[#111827]">{item.title}</span>
                    {item.subtitle ? (
                      <span className="font-semibold" style={{ color: accentColor }}>
                        {" "}
                        — {item.subtitle}
                      </span>
                    ) : null}
                  </p>
                  {item.date ? dateBadge(item.date) : null}
                </div>
                {richTextToPlainText(item.description).trim() ? (
                  <RichTextContent
                    value={item.description}
                    className="text-[0.92em] leading-relaxed text-[#4B5563]"
                  />
                ) : null}
              </div>
            ))}
        </div>
      </Section>
    ));

  const personalLine = (light = false) =>
    personal.length > 0 ? (
      <p className={cn("mt-2 text-[0.8em] uppercase tracking-wide", light ? "text-white/70" : "text-[#9CA3AF]")}>
        {personal.join("  ·  ")}
      </p>
    ) : null;

  const nameBlock = (light = false, showContacts = true) => {
    const centered = key === "luxe";
    const nameColor = light ? "#FFFFFF" : key === "luxe" || key === "simple" ? "#111827" : accentColor;
    return (
      <div className={cn("min-w-0", centered && "flex flex-col items-center text-center")}>
        {!centered ? (
          <div className="mb-3 h-1 w-12 rounded-full" style={{ backgroundColor: light ? "#FFFFFF" : accentColor }} />
        ) : null}
        <h1 className="text-[2.15em] font-extrabold leading-none tracking-tight" style={{ color: nameColor }}>
          {name}
        </h1>
        {basics.headline ? (
          <p className={cn("mt-2 text-[1.05em] font-medium", light ? "text-white/85" : "text-[#4B5563]")}>
            {basics.headline}
          </p>
        ) : null}
        {showContacts ? contactsInline(light, centered) : null}
        {showContacts ? personalLine(light) : null}
      </div>
    );
  };

  const sectionNodes: Partial<Record<CvSectionKey, ReactNode>> = {
    summary: profileSec,
    experiences: expSec,
    education: eduSec,
    skills: skillsSec,
    languages: langSec,
    certifications: certSec,
    interests: interestsSec,
    qualities: qualitiesSec,
    custom_sections: customSecs.length ? <>{customSecs}</> : null,
  };

  const ordered = resolveSectionKeys(content.section_order ?? [], content.hidden_sections ?? []);
  const renderKeys = (keys: readonly CvSectionKey[]) =>
    keys.map((key) => <Fragment key={key}>{sectionNodes[key]}</Fragment>);

  const mainBody = <>{renderKeys(ordered.filter((key) => SECTION_ZONES.MAIN.includes(key)))}</>;

  const sideBody = <>{renderKeys(ordered.filter((key) => SECTION_ZONES.SIDE.includes(key)))}</>;

  const fullBody = <>{renderKeys(ordered)}</>;

  let inner: ReactNode;
  if (family === "sidebar") {
    inner = (
      <div className="grid min-h-[1120px] grid-cols-[30%_70%]">
        <aside
          className="space-y-7 px-6 py-9"
          style={isMetro ? { backgroundColor: accentColor, color: "#fff" } : { backgroundColor: `${accentColor}12` }}
        >
          <div className="flex flex-col items-center gap-4">
            {photo("h-[118px] w-[118px]")}
            <div className="w-full">{contactsStack(isMetro)}</div>
            {personal.length ? (
              <p className={cn("w-full text-left text-[0.8em] uppercase tracking-wide", isMetro ? "text-white/70" : "text-[#9CA3AF]")}>
                {personal.join("  ·  ")}
              </p>
            ) : null}
          </div>
          {sideBody}
        </aside>
        <div className="space-y-7 px-9 py-9">
          {nameBlock(false, false)}
          <div className="h-px w-full" style={{ backgroundColor: `${accentColor}30` }} />
          {mainBody}
        </div>
      </div>
    );
  } else if (family === "banner") {
    inner = (
      <>
        <header className="px-10 py-8" style={{ backgroundColor: accentColor }}>
          <div className="flex items-center justify-between gap-6">
            {nameBlock(true)}
            {photo()}
          </div>
        </header>
        <div className="min-h-[920px] space-y-7 px-10 py-8">{fullBody}</div>
      </>
    );
  } else {
    inner = (
      <>
        <header
          className="px-10 pt-10 pb-6"
          style={
            key === "elegant"
              ? { borderLeft: `6px solid ${accentColor}` }
              : key === "luxe"
                ? { borderBottom: "4px double #111827" }
                : { borderBottom: "1px solid #E5E7EB" }
          }
        >
          <div className={cn("flex gap-6", key === "luxe" ? "flex-col items-center" : "items-start justify-between")}>
            {nameBlock()}
            {photo()}
          </div>
        </header>
        <div className="min-h-[920px] space-y-7 px-10 py-8">{fullBody}</div>
      </>
    );
  }

  return (
    <article
      aria-label={decorative ? undefined : "Aperçu du CV"}
      aria-hidden={decorative || undefined}
      className="w-[820px] shrink-0 overflow-hidden rounded-lg bg-white text-[#1F2937] shadow-xl ring-1 ring-black/5"
      style={{
        fontFamily: fontCss(fontFamily),
        fontSize: `${font_size}pt`,
        lineHeight: Math.max(line_spacing, 1.3),
      }}
    >
      {inner}
    </article>
  );
}


export function ResumePreview(props: ResumePreviewProps) {
  const outerRef = useRef<HTMLDivElement | null>(null);
  const innerRef = useRef<HTMLDivElement | null>(null);
  const [scale, setScale] = useState(1);
  const [innerHeight, setInnerHeight] = useState(1120);

  useEffect(() => {
    const outer = outerRef.current;
    const inner = innerRef.current;
    if (!outer || !inner) return;
    const update = () => {
      const width = outer.clientWidth;
      setScale(width > 0 ? Math.min(1, width / 820) : 1);
      setInnerHeight(inner.scrollHeight);
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(outer);
    observer.observe(inner);
    return () => observer.disconnect();
  }, []);

  return (
    <div ref={outerRef} className="w-full" style={{ height: `${innerHeight * scale}px` }}>
      <div
        ref={innerRef}
        className="origin-top-left"
        style={{ width: "820px", transform: `scale(${scale})` }}
      >
        <ResumePreviewSheet {...props} />
      </div>
    </div>
  );
}
