import copy
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError, ConflictError, NotFoundError
from app.modules.audit import service as audit_service
from app.modules.marketplace.models import MarketplaceInstallation, MarketplaceListing
from app.modules.organizations.models import Organization
from app.modules.users.models import User
from app.modules.workflows import service as workflows_service
from app.modules.workflows.models import WorkflowDefinition

SYSTEM_ORG_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
SYSTEM_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")
SYSTEM_ORG_SLUG = "marketplace-smartwork-internal"
SYSTEM_USER_EMAIL = "marketplace-system@internal.smartwork"

DEFAULT_LISTINGS: tuple[dict[str, Any], ...] = (
    {
        "id": uuid.UUID("00000000-0000-4000-8000-000000000101"),
        "name": "Comité mensuel",
        "description": "Crée la tâche de préparation et notifie l'équipe.",
        "category": "Gouvernance",
        "steps": [
            {
                "type": "create_task",
                "config": {"title": "Compiler les KPI du mois", "priority": "high"},
            },
            {
                "type": "notification",
                "config": {
                    "title": "Comité mensuel prêt",
                    "body": "Les éléments du comité ont été préparés.",
                },
            },
        ],
    },
    {
        "id": uuid.UUID("00000000-0000-4000-8000-000000000102"),
        "name": "Revue des factures",
        "description": "Crée une tâche de contrôle des factures fournisseurs.",
        "category": "Finance",
        "steps": [
            {
                "type": "create_task",
                "config": {
                    "title": "Contrôler les factures du mois",
                    "priority": "medium",
                },
            }
        ],
    },
    {
        "id": uuid.UUID("00000000-0000-4000-8000-000000000103"),
        "name": "Digest hebdomadaire",
        "description": "Envoie un rappel pour préparer le rapport hebdomadaire.",
        "category": "Reporting",
        "steps": [
            {
                "type": "notification",
                "config": {
                    "title": "Rapport hebdomadaire",
                    "body": "Pensez à générer et valider le rapport de la semaine.",
                },
            }
        ],
    },
)

EDITABLE_STATUSES = {"draft", "rejected"}
WITHDRAWABLE_STATUSES = {"pending", "approved", "published"}


def _ensure_system_actor(db: Session) -> tuple[uuid.UUID, uuid.UUID]:
    organization = db.get(Organization, SYSTEM_ORG_ID)
    if organization is None:
        organization = db.execute(
            select(Organization).where(Organization.slug == SYSTEM_ORG_SLUG)
        ).scalar_one_or_none()
    if organization is None:
        organization = Organization(
            id=SYSTEM_ORG_ID,
            name="Marketplace SmartWork",
            slug=SYSTEM_ORG_SLUG,
            status="active",
        )
        db.add(organization)
        db.flush()

    user = db.get(User, SYSTEM_USER_ID)
    if user is None:
        user = db.execute(
            select(User).where(User.email == SYSTEM_USER_EMAIL)
        ).scalar_one_or_none()
    if user is None:
        user = User(
            id=SYSTEM_USER_ID,
            email=SYSTEM_USER_EMAIL,
            password_hash="!unusable",
            full_name="Équipe Marketplace",
            is_active=False,
            is_superuser=False,
            is_platform_admin=False,
        )
        db.add(user)
        db.flush()

    return organization.id, user.id


def ensure_default_listings(db: Session) -> None:
    default_ids = [template["id"] for template in DEFAULT_LISTINGS]
    existing_ids = set(
        db.execute(
            select(MarketplaceListing.id).where(MarketplaceListing.id.in_(default_ids))
        )
        .scalars()
        .all()
    )
    missing = [template for template in DEFAULT_LISTINGS if template["id"] not in existing_ids]
    if not missing:
        return

    organization_id, user_id = _ensure_system_actor(db)
    now = datetime.now(UTC)
    for template in missing:
        db.add(
            MarketplaceListing(
                id=template["id"],
                organization_id=organization_id,
                created_by=user_id,
                updated_by=user_id,
                name=template["name"],
                description=template["description"],
                category=template["category"],
                steps=copy.deepcopy(template["steps"]),
                status="published",
                version=1,
                reviewed_by=user_id,
                reviewed_at=now,
                submitted_at=now,
                published_at=now,
            )
        )
    db.flush()


def _get_listing(db: Session, listing_id: uuid.UUID) -> MarketplaceListing:
    listing = db.get(MarketplaceListing, listing_id)
    if listing is None:
        raise NotFoundError("Annonce Marketplace introuvable.")
    return listing


def _get_org_listing(
    db: Session, *, organization_id: uuid.UUID, listing_id: uuid.UUID
) -> MarketplaceListing:
    listing = db.get(MarketplaceListing, listing_id)
    if listing is None or listing.organization_id != organization_id:
        raise NotFoundError("Annonce Marketplace introuvable.")
    return listing


def list_published_listings(
    db: Session,
    *,
    q: str | None = None,
    category: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[MarketplaceListing]:
    ensure_default_listings(db)
    filters: list[Any] = [MarketplaceListing.status == "published"]
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                MarketplaceListing.name.ilike(pattern),
                MarketplaceListing.description.ilike(pattern),
                MarketplaceListing.category.ilike(pattern),
            )
        )
    if category and category.strip():
        filters.append(
            func.lower(MarketplaceListing.category) == category.strip().lower()
        )
    return list(
        db.execute(
            select(MarketplaceListing)
            .where(*filters)
            .order_by(
                MarketplaceListing.published_at.desc(),
                MarketplaceListing.created_at.desc(),
                MarketplaceListing.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )


def list_organization_listings(
    db: Session,
    *,
    organization_id: uuid.UUID,
    status: str | None = None,
    q: str | None = None,
) -> list[MarketplaceListing]:
    filters: list[Any] = [MarketplaceListing.organization_id == organization_id]
    if status and status.strip():
        filters.append(MarketplaceListing.status == status.strip())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                MarketplaceListing.name.ilike(pattern),
                MarketplaceListing.description.ilike(pattern),
                MarketplaceListing.category.ilike(pattern),
            )
        )
    return list(
        db.execute(
            select(MarketplaceListing)
            .where(*filters)
            .order_by(MarketplaceListing.updated_at.desc(), MarketplaceListing.id.asc())
        )
        .scalars()
        .all()
    )


def get_visible_listing(
    db: Session, *, organization_id: uuid.UUID, listing_id: uuid.UUID
) -> MarketplaceListing:
    ensure_default_listings(db)
    listing = _get_listing(db, listing_id)
    if listing.status != "published" and listing.organization_id != organization_id:
        raise NotFoundError("Annonce Marketplace introuvable.")
    return listing


def create_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    data: dict[str, Any],
) -> MarketplaceListing:
    listing = MarketplaceListing(
        organization_id=organization_id,
        created_by=actor_id,
        updated_by=actor_id,
        status="draft",
        version=1,
        steps=copy.deepcopy(data.get("steps", [])),
        name=data["name"],
        description=data["description"],
        category=data["category"],
    )
    db.add(listing)
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.create",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"name": listing.name, "category": listing.category},
    )
    db.flush()
    return listing


def update_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
    data: dict[str, Any],
) -> MarketplaceListing:
    listing = _get_org_listing(
        db, organization_id=organization_id, listing_id=listing_id
    )
    if listing.status not in EDITABLE_STATUSES:
        raise AppError("Seule une annonce en brouillon ou refusée peut être modifiée.")

    for field in ("name", "description", "category", "steps"):
        if field in data:
            value = copy.deepcopy(data[field]) if field == "steps" else data[field]
            setattr(listing, field, value)
    listing.updated_by = actor_id
    listing.status = "draft"
    listing.rejection_reason = None
    listing.reviewed_by = None
    listing.reviewed_at = None
    listing.submitted_at = None
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.update",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"fields": sorted(data.keys())},
    )
    db.flush()
    return listing


def submit_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
) -> MarketplaceListing:
    listing = _get_org_listing(
        db, organization_id=organization_id, listing_id=listing_id
    )
    if listing.status not in EDITABLE_STATUSES:
        raise AppError("Seule une annonce en brouillon ou refusée peut être soumise.")
    if not listing.steps:
        raise AppError("Au moins une étape est requise pour soumettre l'annonce.")
    errors = workflows_service.validate_steps(listing.steps)
    if errors:
        raise AppError("; ".join(errors))

    listing.status = "pending"
    listing.submitted_at = datetime.now(UTC)
    listing.rejection_reason = None
    listing.reviewed_by = None
    listing.reviewed_at = None
    listing.updated_by = actor_id
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.submit",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"version": listing.version},
    )
    db.flush()
    return listing


def publish_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
) -> MarketplaceListing:
    listing = _get_org_listing(
        db, organization_id=organization_id, listing_id=listing_id
    )
    if listing.status != "approved":
        raise AppError("Seule une annonce approuvée peut être publiée.")
    listing.status = "published"
    listing.published_at = datetime.now(UTC)
    listing.updated_by = actor_id
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.publish",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"version": listing.version},
    )
    db.flush()
    return listing


def withdraw_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
) -> MarketplaceListing:
    listing = _get_org_listing(
        db, organization_id=organization_id, listing_id=listing_id
    )
    if listing.status not in WITHDRAWABLE_STATUSES:
        raise AppError("Cette annonce ne peut pas être retirée.")
    listing.status = "withdrawn"
    listing.updated_by = actor_id
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.withdraw",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={"version": listing.version},
    )
    db.flush()
    return listing


def create_new_version(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
) -> MarketplaceListing:
    source = _get_org_listing(
        db, organization_id=organization_id, listing_id=listing_id
    )
    if source.status == "draft":
        raise AppError("Un brouillon peut être modifié directement.")
    listing = MarketplaceListing(
        organization_id=organization_id,
        created_by=actor_id,
        updated_by=actor_id,
        name=source.name,
        description=source.description,
        category=source.category,
        steps=copy.deepcopy(source.steps),
        status="draft",
        version=source.version + 1,
        previous_version_id=source.id,
    )
    db.add(listing)
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.new_version",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={
            "previous_version_id": str(source.id),
            "version": listing.version,
        },
    )
    db.flush()
    return listing


def list_moderation_queue(
    db: Session,
    *,
    status: str | None = "pending",
    q: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[MarketplaceListing]:
    filters: list[Any] = []
    if status and status.strip() and status.strip() != "all":
        filters.append(MarketplaceListing.status == status.strip())
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        filters.append(
            or_(
                MarketplaceListing.name.ilike(pattern),
                MarketplaceListing.description.ilike(pattern),
                MarketplaceListing.category.ilike(pattern),
            )
        )
    return list(
        db.execute(
            select(MarketplaceListing)
            .where(*filters)
            .order_by(
                MarketplaceListing.submitted_at.asc(),
                MarketplaceListing.created_at.asc(),
                MarketplaceListing.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )


def approve_listing(
    db: Session, *, listing_id: uuid.UUID, moderator_id: uuid.UUID
) -> MarketplaceListing:
    listing = _get_listing(db, listing_id)
    if listing.status != "pending":
        raise AppError("Seule une annonce en attente peut être approuvée.")
    listing.status = "approved"
    listing.reviewed_by = moderator_id
    listing.reviewed_at = datetime.now(UTC)
    listing.rejection_reason = None
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.approve",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=listing.organization_id,
        actor_id=moderator_id,
        meta={"version": listing.version},
    )
    db.flush()
    return listing


def reject_listing(
    db: Session,
    *,
    listing_id: uuid.UUID,
    moderator_id: uuid.UUID,
    reason: str,
) -> MarketplaceListing:
    listing = _get_listing(db, listing_id)
    if listing.status != "pending":
        raise AppError("Seule une annonce en attente peut être refusée.")
    cleaned_reason = reason.strip()
    if not cleaned_reason:
        raise AppError("Un motif de refus est requis.")
    listing.status = "rejected"
    listing.reviewed_by = moderator_id
    listing.reviewed_at = datetime.now(UTC)
    listing.rejection_reason = cleaned_reason
    db.flush()
    audit_service.record(
        db,
        action="marketplace.listing.reject",
        resource_type="marketplace_listing",
        resource_id=str(listing.id),
        organization_id=listing.organization_id,
        actor_id=moderator_id,
        meta={"version": listing.version, "reason": cleaned_reason},
    )
    db.flush()
    return listing


def list_installations(
    db: Session, *, organization_id: uuid.UUID
) -> list[MarketplaceInstallation]:
    return list(
        db.execute(
            select(MarketplaceInstallation)
            .where(MarketplaceInstallation.organization_id == organization_id)
            .order_by(
                MarketplaceInstallation.created_at.desc(),
                MarketplaceInstallation.id.asc(),
            )
        )
        .scalars()
        .all()
    )


def install_listing(
    db: Session,
    *,
    organization_id: uuid.UUID,
    actor_id: uuid.UUID,
    listing_id: uuid.UUID,
) -> WorkflowDefinition:
    ensure_default_listings(db)
    listing = db.get(MarketplaceListing, listing_id)
    if listing is None or listing.status != "published":
        raise NotFoundError("Annonce Marketplace introuvable.")
    existing = db.execute(
        select(MarketplaceInstallation).where(
            MarketplaceInstallation.organization_id == organization_id,
            MarketplaceInstallation.listing_id == listing.id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        raise ConflictError("Cette automatisation est déjà installée.")

    workflow = workflows_service.create_workflow(
        db,
        organization_id=organization_id,
        user_id=actor_id,
        data={
            "name": listing.name,
            "description": listing.description,
            "trigger_type": "manual",
            "steps": copy.deepcopy(listing.steps),
        },
    )
    installation = MarketplaceInstallation(
        organization_id=organization_id,
        listing_id=listing.id,
        workflow_id=workflow.id,
        installed_by=actor_id,
    )
    db.add(installation)
    db.flush()
    audit_service.record(
        db,
        action="marketplace.install",
        resource_type="workflow",
        resource_id=str(workflow.id),
        organization_id=organization_id,
        actor_id=actor_id,
        meta={
            "listing_id": str(listing.id),
            "installation_id": str(installation.id),
            "version": listing.version,
        },
    )
    db.flush()
    return workflow
