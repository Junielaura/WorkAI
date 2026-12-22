from dataclasses import dataclass

from app.core.errors import AppError

SUPPORTED_FORMATS: tuple[str, ...] = ("docx", "pdf", "xlsx", "pptx")


@dataclass(frozen=True)
class SectionSpec:
    key: str
    heading: str
    kind: str


@dataclass(frozen=True)
class DeliverableTemplate:
    key: str
    name: str
    description: str
    version: str
    formats: tuple[str, ...]
    requires_approval: bool
    sections: tuple[SectionSpec, ...]


TEMPLATES: dict[str, DeliverableTemplate] = {
    "executive_brief": DeliverableTemplate(
        key="executive_brief",
        name="Note de synthèse",
        description="Synthèse courte et sourcée pour décideurs.",
        version="1.0",
        formats=SUPPORTED_FORMATS,
        requires_approval=False,
        sections=(
            SectionSpec("context", "Contexte", "paragraph"),
            SectionSpec("key_points", "Points clés", "bullets"),
            SectionSpec("key_figures", "Chiffres clés", "table"),
            SectionSpec("analysis", "Analyse", "paragraph"),
            SectionSpec("sources", "Sources", "sources"),
        ),
    ),
    "activity_report": DeliverableTemplate(
        key="activity_report",
        name="Rapport d'activité",
        description="Rapport structuré avec chiffres déterministes et validation.",
        version="1.0",
        formats=SUPPORTED_FORMATS,
        requires_approval=True,
        sections=(
            SectionSpec("summary", "Résumé", "paragraph"),
            SectionSpec("context", "Contexte", "paragraph"),
            SectionSpec("key_figures", "Chiffres clés", "table"),
            SectionSpec("analysis", "Analyse", "bullets"),
            SectionSpec("next_steps", "Prochaines étapes", "bullets"),
            SectionSpec("sources", "Sources", "sources"),
        ),
    ),
    "data_workbook": DeliverableTemplate(
        key="data_workbook",
        name="Classeur de synthèse",
        description="Classeur de données et agrégats calculés, sans estimation.",
        version="1.0",
        formats=SUPPORTED_FORMATS,
        requires_approval=False,
        sections=(
            SectionSpec("overview", "Vue d'ensemble", "paragraph"),
            SectionSpec("key_figures", "Chiffres clés", "table"),
            SectionSpec("data_notes", "Notes sur les données", "paragraph"),
            SectionSpec("sources", "Sources", "sources"),
        ),
    ),
    "presentation": DeliverableTemplate(
        key="presentation",
        name="Présentation",
        description="Support de présentation synthétique et sourcé.",
        version="1.0",
        formats=SUPPORTED_FORMATS,
        requires_approval=False,
        sections=(
            SectionSpec("context", "Contexte", "paragraph"),
            SectionSpec("key_points", "Points clés", "bullets"),
            SectionSpec("key_figures", "Chiffres clés", "table"),
            SectionSpec("analysis", "Analyse", "bullets"),
            SectionSpec("next_steps", "Prochaines étapes", "bullets"),
            SectionSpec("sources", "Sources", "sources"),
        ),
    ),
}


def list_templates() -> list[DeliverableTemplate]:
    return list(TEMPLATES.values())


def get_template(key: str) -> DeliverableTemplate:
    template = TEMPLATES.get(key)
    if template is None:
        raise AppError(f"Modèle de livrable inconnu : {key}")
    return template
