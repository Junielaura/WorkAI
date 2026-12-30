import re
import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TemplateKey = Literal[
    "classic",
    "professional",
    "simple",
    "elegant",
    "luxe",
    "vertical",
    "circular",
    "metro",
    "horizontal",
    "modern",
    "informel",
    "chrono",
]
FontFamily = Literal["helvetica", "georgia", "calibri"]
CvLanguage = Literal["fr", "en"]
CvTemplateFamily = Literal["classic", "sidebar", "banner", "timeline"]

_DATE_RE = re.compile(r"^\d{4}(-\d{2})?$")
_BIRTH_DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

MAX_SHORT = 255
MAX_TEXT = 5000

SECTION_KEYS = (
    "summary",
    "experiences",
    "education",
    "skills",
    "languages",
    "certifications",
    "interests",
    "qualities",
    "custom_sections",
)
DEFAULT_SECTION_ORDER = SECTION_KEYS


def _clean_section_keys(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values or []:
        if value in SECTION_KEYS and value not in seen:
            seen.add(value)
            result.append(value)
    return result


def ordered_section_keys(section_order: list[str], hidden_sections: list[str]) -> list[str]:
    ordered = _clean_section_keys(section_order)
    hidden = set(_clean_section_keys(hidden_sections))
    result = [key for key in ordered if key not in hidden]
    result += [
        key for key in DEFAULT_SECTION_ORDER if key not in ordered and key not in hidden
    ]
    return result


def _validate_date(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if not _DATE_RE.match(value):
        raise ValueError("La date doit être au format AAAA ou AAAA-MM.")
    return value


class Basics(BaseModel):
    first_name: str = Field(default="", max_length=MAX_SHORT)
    last_name: str = Field(default="", max_length=MAX_SHORT)
    headline: str = Field(default="", max_length=MAX_SHORT)
    email: str = Field(default="", max_length=MAX_SHORT)
    phone: str = Field(default="", max_length=64)
    address: str = Field(default="", max_length=MAX_SHORT)
    city: str = Field(default="", max_length=128)
    departement: str = Field(default="", max_length=128)
    region: str = Field(default="", max_length=128)
    country: str = Field(default="", max_length=128)
    linkedin_url: str = Field(default="", max_length=MAX_SHORT)
    website: str = Field(default="", max_length=MAX_SHORT)
    birth_date: str | None = None
    birth_place: str = Field(default="", max_length=128)
    nationality: str = Field(default="", max_length=128)
    driving_license: str = Field(default="", max_length=128)
    marital_status: str = Field(default="", max_length=64)

    @field_validator("birth_date")
    @classmethod
    def _check_birth_date(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not _BIRTH_DATE_RE.match(value):
            raise ValueError("La date doit être au format AAAA, AAAA-MM ou AAAA-MM-JJ.")
        return value


class Experience(BaseModel):
    title: str = Field(default="", max_length=MAX_SHORT)
    company: str = Field(default="", max_length=MAX_SHORT)
    location: str = Field(default="", max_length=MAX_SHORT)
    start_date: str | None = None
    end_date: str | None = None
    current: bool = False
    description: str = Field(default="", max_length=MAX_TEXT)
    achievements: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("start_date", "end_date")
    @classmethod
    def _check_dates(cls, value: str | None) -> str | None:
        return _validate_date(value)


class Education(BaseModel):
    degree: str = Field(default="", max_length=MAX_SHORT)
    school: str = Field(default="", max_length=MAX_SHORT)
    location: str = Field(default="", max_length=MAX_SHORT)
    start_date: str | None = None
    end_date: str | None = None
    current: bool = False
    description: str = Field(default="", max_length=MAX_TEXT)

    @field_validator("start_date", "end_date")
    @classmethod
    def _check_dates(cls, value: str | None) -> str | None:
        return _validate_date(value)


class Skill(BaseModel):
    name: str = Field(default="", max_length=128)
    level: int | None = Field(default=3, ge=1, le=5)
    category: str = Field(default="", max_length=128)


class Language(BaseModel):
    name: str = Field(default="", max_length=128)
    level: str = Field(default="", max_length=32)


class Certification(BaseModel):
    name: str = Field(default="", max_length=MAX_SHORT)
    issuer: str = Field(default="", max_length=MAX_SHORT)
    date: str | None = None
    url: str = Field(default="", max_length=MAX_SHORT)

    @field_validator("date")
    @classmethod
    def _check_date(cls, value: str | None) -> str | None:
        return _validate_date(value)


class Interest(BaseModel):
    name: str = Field(default="", max_length=128)


class CustomSectionItem(BaseModel):
    title: str = Field(default="", max_length=MAX_SHORT)
    subtitle: str = Field(default="", max_length=MAX_SHORT)
    date: str = Field(default="", max_length=64)
    description: str = Field(default="", max_length=MAX_TEXT)


class CustomSection(BaseModel):
    title: str = Field(default="", max_length=128)
    items: list[CustomSectionItem] = Field(default_factory=list, max_length=20)


class ResumeContent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    basics: Basics = Field(default_factory=Basics)
    summary: str = Field(default="", max_length=MAX_TEXT)
    experiences: list[Experience] = Field(default_factory=list, max_length=20)
    education: list[Education] = Field(default_factory=list, max_length=20)
    skills: list[Skill] = Field(default_factory=list, max_length=50)
    languages: list[Language] = Field(default_factory=list, max_length=20)
    certifications: list[Certification] = Field(default_factory=list, max_length=20)
    interests: list[Interest] = Field(default_factory=list, max_length=20)
    qualities: list[str] = Field(default_factory=list, max_length=20)
    custom_sections: list[CustomSection] = Field(default_factory=list, max_length=10)
    section_order: list[str] = Field(default_factory=list, max_length=16)
    hidden_sections: list[str] = Field(default_factory=list, max_length=16)

    @field_validator("section_order", "hidden_sections", mode="after")
    @classmethod
    def _validate_section_keys(cls, value: list[str]) -> list[str]:
        return _clean_section_keys(value)


def _accent(value: str) -> str:
    if not _HEX_RE.match(value):
        raise ValueError("La couleur doit être au format hexadécimal #RRGGBB.")
    return value


class ResumeCreate(BaseModel):
    title: str = Field(default="Mon CV", max_length=120)
    template_key: TemplateKey = "classic"
    accent_color: str = "#2563EB"
    font_family: FontFamily = "helvetica"
    default_font: FontFamily = "helvetica"
    font_size: int = Field(default=10, ge=8, le=14)
    line_spacing: float = Field(default=1.15, ge=1.0, le=2.0)
    language: CvLanguage = "fr"
    content: ResumeContent | None = None
    job_description: str = Field(default="", max_length=10000)

    @field_validator("accent_color")
    @classmethod
    def _check_accent(cls, value: str) -> str:
        return _accent(value)


class ResumeUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    template_key: TemplateKey | None = None
    accent_color: str | None = None
    font_family: FontFamily | None = None
    default_font: FontFamily | None = None
    font_size: int | None = Field(default=None, ge=8, le=14)
    line_spacing: float | None = Field(default=None, ge=1.0, le=2.0)
    language: CvLanguage | None = None
    content: ResumeContent | None = None
    job_description: str | None = Field(default=None, max_length=10000)

    @field_validator("accent_color")
    @classmethod
    def _accent_optional(cls, value: str | None) -> str | None:
        return None if value is None else _accent(value)


class ResumeSummary(BaseModel):
    id: str
    title: str
    template_key: str
    accent_color: str
    status: str
    has_photo: bool
    updated_at: datetime


class ResumeOut(BaseModel):
    id: str
    title: str
    template_key: str
    accent_color: str
    font_family: str
    font_size: int
    line_spacing: float
    language: str
    status: str
    has_photo: bool
    job_description: str = ""
    content: ResumeContent
    created_at: datetime
    updated_at: datetime


class TemplateOut(BaseModel):
    key: str
    name: str
    description: str
    family: CvTemplateFamily
    default_accent: str
    default_font: FontFamily
    supports_photo: bool
    circular_photo: bool


class ImportResult(BaseModel):
    content: ResumeContent
    warnings: list[str]
    photo_base64: str | None = None
    photo_extension: str | None = None


class LinkedInImportRequest(BaseModel):
    url: str = Field(min_length=4, max_length=MAX_SHORT)


class LinkedInImportOut(BaseModel):
    mode: Literal["pdf_required"]
    instructions: str


class LinkedInAuthorizeOut(BaseModel):
    configured: bool
    authorize_url: str | None = None


class LinkedInCallbackRequest(BaseModel):
    code: str = Field(min_length=1, max_length=2048)
    redirect_uri: str | None = Field(default=None, max_length=MAX_SHORT)


class AiSuggestRequest(BaseModel):
    kind: Literal[
        "summary",
        "headline",
        "experience_description",
        "achievements",
        "cover_letter",
        "variants",
        "experience_full",
    ]
    language: Literal["fr", "en"] = "fr"
    current_text: str = Field(default="", max_length=5000)
    context: dict[str, Any] = Field(default_factory=dict)
    resume_id: uuid.UUID | None = None


class AiSuggestResponse(BaseModel):
    text: str
    provider: str
    model: str
    variants: list[str] = Field(default_factory=list)
    description: str = ""
    achievements: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RewriteRequest(BaseModel):
    job_description: str = Field(default="", max_length=10000)
    sections: list[str] | None = None


class RewriteChange(BaseModel):
    field: str
    label: str
    before: str
    after: str


class RewriteResponse(BaseModel):
    content: ResumeContent
    changes: list[RewriteChange]
    warnings: list[str]
    provider: str
    model: str


class CoachMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class CoachRequest(BaseModel):
    messages: list[CoachMessage] = Field(max_length=20)
    resume_id: uuid.UUID | None = None
    job_description: str = Field(default="", max_length=10000)
    language: CvLanguage = "fr"


class CoachResponse(BaseModel):
    reply: str
    provider: str
    model: str


class TranslateRequest(BaseModel):
    target_language: CvLanguage


class TranslateResponse(BaseModel):
    content: ResumeContent
    provider: str
    model: str


class AnalysisRequest(BaseModel):
    content: ResumeContent
    job_description: str = Field(default="", max_length=10000)
    language: CvLanguage = "fr"


class AnalysisCheck(BaseModel):
    id: str
    label: str
    status: Literal["pass", "warn", "fail"]
    weight: int
    detail: str = ""
    suggestion: str = ""


class KeywordMatch(BaseModel):
    matched: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    coverage: float = 0.0


class SpellingIssue(BaseModel):
    word: str
    suggestion: str
    context: str


class AnalysisOut(BaseModel):
    ats_score: int
    job_match_score: int | None
    checks: list[AnalysisCheck]
    keywords: KeywordMatch | None
    action_verbs: list[str]
    weak_verbs: list[str]
    quantified_count: int
    quantified_ratio: float
    date_issues: list[str]
    missing_fields: list[str]
    word_count: int
    page_estimate: float
    spelling_issues: list[SpellingIssue]
    top_fixes: list[str]


class CoverLetterCreate(BaseModel):
    title: str = Field(default="Lettre de motivation", max_length=120)
    recipient_name: str = Field(default="", max_length=120)
    recipient_company: str = Field(default="", max_length=120)
    recipient_address: str = Field(default="", max_length=255)
    job_title: str = Field(default="", max_length=120)
    city: str = Field(default="", max_length=128)
    body: str = Field(default="", max_length=10000)
    resume_id: uuid.UUID | None = None
    template_key: TemplateKey = "classic"
    accent_color: str = "#2563EB"
    font_family: FontFamily = "helvetica"
    font_size: int = Field(default=10, ge=8, le=14)
    line_spacing: float = Field(default=1.15, ge=1.0, le=2.0)
    language: CvLanguage = "fr"

    @field_validator("accent_color")
    @classmethod
    def _check_accent(cls, value: str) -> str:
        return _accent(value)


class CoverLetterUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    recipient_name: str | None = Field(default=None, max_length=120)
    recipient_company: str | None = Field(default=None, max_length=120)
    recipient_address: str | None = Field(default=None, max_length=255)
    job_title: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=128)
    body: str | None = Field(default=None, max_length=10000)
    resume_id: uuid.UUID | None = None
    template_key: TemplateKey | None = None
    accent_color: str | None = None
    font_family: FontFamily | None = None
    font_size: int | None = Field(default=None, ge=8, le=14)
    line_spacing: float | None = Field(default=None, ge=1.0, le=2.0)
    language: CvLanguage | None = None

    @field_validator("accent_color")
    @classmethod
    def _accent_optional(cls, value: str | None) -> str | None:
        return None if value is None else _accent(value)


class CoverLetterSummary(BaseModel):
    id: str
    title: str
    job_title: str
    updated_at: datetime


class CoverLetterOut(BaseModel):
    id: str
    title: str
    recipient_name: str
    recipient_company: str
    recipient_address: str
    job_title: str
    city: str
    body: str
    resume_id: str | None
    template_key: str
    accent_color: str
    font_family: str
    font_size: int
    line_spacing: float
    language: str
    status: str
    created_at: datetime
    updated_at: datetime


class ResumeSnapshot(BaseModel):
    title: str
    template_key: str
    accent_color: str
    font_family: str
    font_size: int
    line_spacing: float
    language: str
    job_description: str = ""
    content: ResumeContent
    status: str


VersionSource = Literal["manual", "restore", "import", "ai"]


Source = Literal["manual", "import", "ai", "edit"]


class ResumeVersionCreate(BaseModel):
    label: str = Field(default="", max_length=120)
    source: Source = "manual"


class ResumeVersionSummary(BaseModel):
    id: str
    label: str
    source: str
    created_at: datetime


class ResumeVersionOut(ResumeVersionSummary):
    snapshot: ResumeSnapshot


class ShareState(BaseModel):
    enabled: bool
    token: str | None


class PublicResumeOut(BaseModel):
    title: str
    template_key: str
    accent_color: str
    font_family: str
    font_size: int
    line_spacing: float
    language: str
    content: ResumeContent
    has_photo: bool
    updated_at: datetime


class ResumeCommentCreate(BaseModel):
    section_key: str = Field(default="", max_length=64)
    body: str = Field(max_length=5000)


class ResumeCommentUpdate(BaseModel):
    body: str | None = Field(default=None, max_length=5000)
    resolved: bool | None = None


class ResumeCommentOut(BaseModel):
    id: str
    resume_id: str
    author_id: str
    author_name: str
    section_key: str
    body: str
    resolved: bool
    created_at: datetime
    updated_at: datetime


CollaboratorRole = Literal["editor", "viewer"]


class ResumeCollaboratorCreate(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: CollaboratorRole = "editor"


class ResumeCollaboratorOut(BaseModel):
    id: str
    user_id: str
    email: str
    full_name: str
    role: str
    created_at: datetime
