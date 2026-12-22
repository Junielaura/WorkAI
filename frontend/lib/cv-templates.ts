import type {
  CvFont,
  CvLanguage,
  CvSectionKey,
  CvTemplate,
  CvTemplateKey,
  ResumeBasics,
  ResumeCertification,
  ResumeContent,
  ResumeCustomSection,
  ResumeEducation,
  ResumeExperience,
  ResumeInterest,
  ResumeLanguage,
  ResumeSkill,
} from "@/lib/cv-api";
import { richTextToPlainText } from "@/lib/rich-text";

export type { CvSectionKey, CvTemplate, CvTemplateFamily } from "@/lib/cv-api";
import type { CvTemplateFamily } from "@/lib/cv-api";

export const CV_TEMPLATE_KEY_MAP: Record<string, CvTemplateKey> = { minimal: "simple" };

export const CV_TEMPLATES: CvTemplate[] = [
  {
    key: "classic",
    name: "Classique",
    description: "Mise en page sobre en une colonne, lisible et compatible ATS.",
    family: "classic",
    default_accent: "#2563EB",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "professional",
    name: "Professionnel",
    description: "Modèle de CV évocateur de tradition et de précision.",
    family: "classic",
    default_accent: "#1E3A8A",
    default_font: "georgia",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "simple",
    name: "Simple",
    description: "Épuré, sans photo par défaut, centré sur le contenu.",
    family: "classic",
    default_accent: "#374151",
    default_font: "helvetica",
    supports_photo: false,
    circular_photo: false,
  },
  {
    key: "elegant",
    name: "Élégante",
    description: "Un modèle de CV contemporain fait de contrastes et de lignes marquées.",
    family: "classic",
    default_accent: "#7C2D12",
    default_font: "georgia",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "luxe",
    name: "Luxe",
    description: "Sobriété et élégance sont les maîtres mots de ce modèle de CV à la mise en page raffinée.",
    family: "classic",
    default_accent: "#111827",
    default_font: "georgia",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "vertical",
    name: "Vertical",
    description: "Barre latérale avec photo et coordonnées.",
    family: "sidebar",
    default_accent: "#0F766E",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "circular",
    name: "Circulaire",
    description: "Photo encadrée d'un cercle dans la barre latérale.",
    family: "sidebar",
    default_accent: "#7C3AED",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: true,
  },
  {
    key: "metro",
    name: "Metro",
    description: "Les blocs de couleur mêlent graphisme franc et sobriété dans ce modèle de CV créatif.",
    family: "sidebar",
    default_accent: "#EA580C",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "horizontal",
    name: "Horizontal",
    description: "Mise en page épurée avec une en-tête horizontale.",
    family: "banner",
    default_accent: "#2563EB",
    default_font: "calibri",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "modern",
    name: "Moderne",
    description: "Un modèle de CV accrocheur pour souligner votre candidature au moyen de la couleur.",
    family: "banner",
    default_accent: "#0F766E",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "informel",
    name: "Informel",
    description: "Un modèle de CV moderne avec couleur franche et audace.",
    family: "banner",
    default_accent: "#DB2777",
    default_font: "helvetica",
    supports_photo: true,
    circular_photo: false,
  },
  {
    key: "chrono",
    name: "Chrono",
    description: "Un design moderne empreint de dynamisme centré sur les étapes de votre carrière.",
    family: "timeline",
    default_accent: "#2563EB",
    default_font: "calibri",
    supports_photo: true,
    circular_photo: false,
  },
];

export const CV_FAMILIES: { key: CvTemplateFamily; label: string }[] = [
  { key: "classic", label: "Classiques" },
  { key: "sidebar", label: "Colonnes latérales" },
  { key: "banner", label: "Bandeaux" },
  { key: "timeline", label: "Chronologies" },
];

export const ACCENT_PRESETS = [
  "#2563EB",
  "#0F766E",
  "#7C3AED",
  "#DB2777",
  "#EA580C",
  "#047857",
  "#B91C1C",
  "#111827",
];

export const FONT_OPTIONS: { value: CvFont; label: string; css: string }[] = [
  { value: "helvetica", label: "Sans-serif (Helvetica)", css: '"Helvetica Neue", Helvetica, Arial, sans-serif' },
  { value: "georgia", label: "Serif (Georgia)", css: 'Georgia, "Times New Roman", serif' },
  { value: "calibri", label: "Calibri", css: 'Calibri, "Segoe UI", sans-serif' },
];

export const LANGUAGE_OPTIONS: { value: CvLanguage; label: string }[] = [
  { value: "fr", label: "Français" },
  { value: "en", label: "English" },
];

export const FONT_SIZE_OPTIONS: { value: number; label: string }[] = [
  { value: 8, label: "8 pt" },
  { value: 9, label: "9 pt" },
  { value: 10, label: "10 pt" },
  { value: 11, label: "11 pt" },
  { value: 12, label: "12 pt" },
  { value: 13, label: "13 pt" },
  { value: 14, label: "14 pt" },
];

export const LINE_SPACING_OPTIONS: { value: number; label: string }[] = [
  { value: 1, label: "Serré" },
  { value: 1.15, label: "Normal" },
  { value: 1.3, label: "Confort" },
  { value: 1.5, label: "Aéré" },
  { value: 1.8, label: "Très aéré" },
];

export const CV_SECTION_KEYS: readonly CvSectionKey[] = [
  "summary",
  "experiences",
  "education",
  "skills",
  "languages",
  "certifications",
  "interests",
  "qualities",
  "custom_sections",
];

export const DEFAULT_SECTION_ORDER: readonly CvSectionKey[] = CV_SECTION_KEYS;

export const SECTION_ZONES: Record<"MAIN" | "SIDE", readonly CvSectionKey[]> = {
  MAIN: ["summary", "experiences", "education", "certifications", "custom_sections"],
  SIDE: ["skills", "languages", "interests", "qualities"],
};

function cleanSectionKeys(values: readonly string[] | null | undefined): CvSectionKey[] {
  const known = new Set<string>(CV_SECTION_KEYS);
  const seen = new Set<CvSectionKey>();
  const result: CvSectionKey[] = [];
  for (const value of values ?? []) {
    if (known.has(value) && !seen.has(value as CvSectionKey)) {
      seen.add(value as CvSectionKey);
      result.push(value as CvSectionKey);
    }
  }
  return result;
}

export function resolveSectionKeys(
  sectionOrder: readonly string[] | null | undefined,
  hidden: readonly string[] | null | undefined,
): CvSectionKey[] {
  const ordered = cleanSectionKeys(sectionOrder);
  const hiddenSet = new Set(cleanSectionKeys(hidden));
  const visibleOrdered = ordered.filter((key) => !hiddenSet.has(key));
  const remainder = DEFAULT_SECTION_ORDER.filter(
    (key) => !ordered.includes(key) && !hiddenSet.has(key),
  );
  return [...visibleOrdered, ...remainder];
}

export function moveItem<T>(list: readonly T[], index: number, dir: -1 | 1): T[] {
  const next = [...list];
  const target = index + dir;
  if (index < 0 || index >= next.length || target < 0 || target >= next.length) return next;
  const [item] = next.splice(index, 1);
  next.splice(target, 0, item);
  return next;
}

export const CV_LABELS: Record<CvLanguage, Record<string, string>> = {
  fr: {
    profile: "Profil",
    experiences: "Expériences",
    education: "Formation",
    skills: "Compétences",
    languages: "Langues",
    certifications: "Certifications",
    interests: "Centres d'intérêt",
    qualities: "Qualités",
    section: "Section",
    born: "Né(e) le",
    born_place: "Né(e) à",
    driving: "Permis",
  },
  en: {
    profile: "Profile",
    experiences: "Experience",
    education: "Education",
    skills: "Skills",
    languages: "Languages",
    certifications: "Certifications",
    interests: "Interests",
    qualities: "Strengths",
    section: "Section",
    born: "Born",
    born_place: "Born in",
    driving: "Driving licence",
  },
};

export function cvLabels(language: CvLanguage): Record<string, string> {
  return CV_LABELS[language] ?? CV_LABELS.fr;
}

export function templateMeta(key: CvTemplateKey): CvTemplate {
  const mapped = CV_TEMPLATE_KEY_MAP[key as string] ?? key;
  return CV_TEMPLATES.find((template) => template.key === mapped) ?? CV_TEMPLATES[0];
}

export function fontCss(font: CvFont): string {
  return FONT_OPTIONS.find((option) => option.value === font)?.css ?? FONT_OPTIONS[0].css;
}

export function emptyExperience(): ResumeExperience {
  return {
    title: "",
    company: "",
    location: "",
    start_date: null,
    end_date: null,
    current: false,
    description: "",
    achievements: [],
  };
}

export function emptyEducation(): ResumeEducation {
  return {
    degree: "",
    school: "",
    location: "",
    start_date: null,
    end_date: null,
    current: false,
    description: "",
  };
}

export function emptySkill(): ResumeSkill {
  return { name: "", level: 3, category: "" };
}

export function emptyLanguage(): ResumeLanguage {
  return { name: "", level: "" };
}

export function emptyCertification(): ResumeCertification {
  return { name: "", issuer: "", date: null, url: "" };
}

export function emptyInterest(): ResumeInterest {
  return { name: "" };
}

export function emptyCustomSection(): ResumeCustomSection {
  return { title: "", items: [{ title: "", subtitle: "", date: "", description: "" }] };
}

export function emptyResumeContent(): ResumeContent {
  return {
    basics: {
      first_name: "",
      last_name: "",
      headline: "",
      email: "",
      phone: "",
      address: "",
      city: "",
      departement: "",
      region: "",
      country: "",
      linkedin_url: "",
      website: "",
      birth_date: null,
      birth_place: "",
      nationality: "",
      driving_license: "",
      marital_status: "",
    },
    summary: "",
    experiences: [],
    education: [],
    skills: [],
    languages: [],
    certifications: [],
    interests: [],
    qualities: [],
    custom_sections: [],
    section_order: [],
    hidden_sections: [],
  };
}

export function formatCvDate(value: string | null | undefined): string {
  if (!value) return "";
  const full = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (full) return `${full[3]}/${full[2]}/${full[1]}`;
  const match = /^(\d{4})-(\d{2})$/.exec(value);
  return match ? `${match[2]}/${match[1]}` : value;
}

export function formatCvPeriod(
  start: string | null,
  end: string | null,
  current: boolean,
  language: CvLanguage,
): string {
  const left = formatCvDate(start);
  const right = current
    ? language === "fr"
      ? "Aujourd'hui"
      : "Present"
    : formatCvDate(end);
  if (left && right) return `${left} — ${right}`;
  return left || right;
}

export function resumeFullName(basics: ResumeBasics): string {
  return `${basics.first_name} ${basics.last_name}`.trim();
}

export function resumeLocationText(basics: ResumeBasics): string {
  const address = basics.address.trim();
  const parts = [
    address,
    basics.city.trim(),
    (basics.departement ?? "").trim(),
    (basics.region ?? "").trim(),
    basics.country.trim(),
  ];
  return parts
    .filter((part, index) => part && (index === 0 || !address.toLowerCase().includes(part.toLowerCase())))
    .join(", ");
}

export function resumeContactItems(basics: ResumeBasics): string[] {
  return [
    basics.email,
    basics.phone,
    resumeLocationText(basics),
    basics.linkedin_url,
    basics.website,
  ].filter((item) => item.trim().length > 0);
}

export function resumePersonalItems(
  basics: ResumeBasics,
  language: CvLanguage,
): string[] {
  const labels = cvLabels(language);
  const born = basics.birth_date
    ? `${labels.born} ${formatCvDate(basics.birth_date)}`
    : "";
  const bornPlace = (basics.birth_place ?? "").trim()
    ? `${labels.born_place} ${basics.birth_place.trim()}`
    : "";
  const driving = basics.driving_license.trim()
    ? `${labels.driving} ${basics.driving_license.trim()}`
    : "";
  return [
    born,
    bornPlace,
    basics.nationality,
    basics.marital_status,
    driving,
  ].filter((item) => item.trim().length > 0);
}

export function suggestResumeTitle(content: ResumeContent): string {
  const name = resumeFullName(content.basics);
  if (name) return `CV ${name}`;
  if (content.basics.headline) return `CV ${content.basics.headline}`;
  return "CV importé";
}

export function resumeFilledSections(content: ResumeContent): number {
  let filled = 0;
  if (resumeFullName(content.basics) || content.basics.email) filled += 1;
  if (richTextToPlainText(content.summary).trim()) filled += 1;
  if (content.experiences.some((item) => item.title || item.company)) filled += 1;
  if (content.education.some((item) => item.degree || item.school)) filled += 1;
  if (content.skills.some((item) => item.name)) filled += 1;
  if (content.languages.some((item) => item.name)) filled += 1;
  if (content.certifications.some((item) => item.name)) filled += 1;
  if (content.interests.some((item) => item.name)) filled += 1;
  if (content.qualities.some((item) => item.trim())) filled += 1;
  if (content.custom_sections.some((item) => item.title)) filled += 1;
  return filled;
}

export function slugify(value: string): string {
  const slug = value
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "cv";
}