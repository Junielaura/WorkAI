import copy
import re
import secrets
import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile

from app.core.config import settings
from app.core.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)
from app.modules.cv import renderers
from app.modules.cv.models import (
    CoverLetter,
    Resume,
    ResumeCollaborator,
    ResumeComment,
    ResumeVersion,
)
from app.modules.cv.schemas import (
    Basics,
    CoverLetterCreate,
    CoverLetterOut,
    CoverLetterSummary,
    CoverLetterUpdate,
    PublicResumeOut,
    ResumeCollaboratorCreate,
    ResumeCollaboratorOut,
    ResumeCommentCreate,
    ResumeCommentOut,
    ResumeCommentUpdate,
    ResumeContent,
    ResumeCreate,
    ResumeOut,
    ResumeSnapshot,
    ResumeSummary,
    ResumeUpdate,
    ResumeVersionOut,
    ResumeVersionSummary,
    ShareState,
)
from app.modules.organizations.models import Membership
from app.modules.users.models import User

PHOTO_EXTENSIONS: dict[str, str] = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
PHOTO_MAX_BYTES = 2 * 1024 * 1024

EXPORT_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _content_dict(content: ResumeContent) -> dict:
    return content.model_dump(mode="json")


def compute_status(content: dict) -> str:
    basics = content.get("basics") or {}
    has_identity = bool(
        str(basics.get("first_name") or "").strip()
        and str(basics.get("last_name") or "").strip()
        and str(basics.get("email") or "").strip()
    )
    has_history = bool(content.get("experiences") or content.get("education"))
    return "complete" if has_identity and has_history else "draft"


def primary_organization_id(db: Session, user_id: uuid.UUID) -> uuid.UUID | None:
    return db.execute(
        select(Membership.organization_id)
        .where(Membership.user_id == user_id)
        .order_by(Membership.created_at)
    ).scalars().first()


def list_resumes(db: Session, user_id: uuid.UUID) -> list[Resume]:
    # Owner resumes
    owner_resumes = list(
        db.execute(
            select(Resume)
            .where(Resume.user_id == user_id)
            .order_by(Resume.updated_at.desc())
        )
        .scalars()
        .all()
    )

    # Collaborator resumes (editor or viewer)
    collab_resumes = list(
        db.execute(
            select(Resume)
            .join(ResumeCollaborator, Resume.id == ResumeCollaborator.resume_id)
            .where(ResumeCollaborator.user_id == user_id)
            .order_by(Resume.updated_at.desc())
        )
        .scalars()
        .all()
    )

    # Combine and deduplicate while preserving order (newest first)
    seen: set[uuid.UUID] = set()
    result: list[Resume] = []
    for r in [*owner_resumes, *collab_resumes]:
        if r.id not in seen:
            seen.add(r.id)
            result.append(r)
    return result


def _get_collaborator(
    db: Session, *, resume_id: uuid.UUID, user_id: uuid.UUID
) -> ResumeCollaborator | None:
    return db.execute(
        select(ResumeCollaborator).where(
            ResumeCollaborator.resume_id == resume_id,
            ResumeCollaborator.user_id == user_id,
        )
    ).scalar_one_or_none()


def get_resume(
    db: Session,
    *,
    user_id: uuid.UUID,
    resume_id: uuid.UUID,
    allow_collaborator: bool = False,
    write: bool = False,
) -> Resume:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise NotFoundError("CV introuvable.")
    if resume.user_id == user_id:
        return resume
    collaborator = _get_collaborator(db, resume_id=resume_id, user_id=user_id)
    if not allow_collaborator:
        if collaborator is not None:
            raise ForbiddenError("Action réservée au propriétaire du CV.")
        raise NotFoundError("CV introuvable.")
    if collaborator is None:
        raise NotFoundError("CV introuvable.")
    if write and collaborator.role != "editor":
        raise ForbiddenError("Seuls les éditeurs peuvent modifier ce CV.")
    return resume


def create_resume(
    db: Session,
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None,
    payload: ResumeCreate,
) -> Resume:
    content = _content_dict(payload.content or ResumeContent())
    resume = Resume(
        user_id=user_id,
        organization_id=organization_id,
        title=payload.title,
        template_key=payload.template_key,
        accent_color=payload.accent_color,
        font_family=payload.font_family,
        font_size=payload.font_size,
        line_spacing=payload.line_spacing,
        language=payload.language,
        content=content,
        status=compute_status(content),
        job_description=payload.job_description,
    )
    db.add(resume)
    db.flush()
    return resume


def update_resume(db: Session, resume: Resume, payload: ResumeUpdate) -> Resume:
    data = payload.model_dump(exclude_unset=True)
    content = data.pop("content", None)
    for key in (
        "title",
        "template_key",
        "accent_color",
        "font_family",
        "font_size",
        "line_spacing",
        "language",
        "job_description",
    ):
        value = data.get(key)
        if value is not None:
            setattr(resume, key, value)
    if content is not None:
        resume.content = content
        resume.status = compute_status(content)
    db.flush()
    return resume


def delete_resume(db: Session, resume: Resume) -> None:
    _remove_file(resume.photo_storage_key)
    db.delete(resume)
    db.flush()


def duplicate_resume(db: Session, resume: Resume) -> Resume:
    duplicate = Resume(
        user_id=resume.user_id,
        organization_id=resume.organization_id,
        title=f"{resume.title} (copie)"[:120],
        template_key=resume.template_key,
        accent_color=resume.accent_color,
        font_family=resume.font_family,
        font_size=resume.font_size,
        line_spacing=resume.line_spacing,
        language=resume.language,
        content=copy.deepcopy(resume.content),
        status=resume.status,
        job_description=resume.job_description,
    )
    db.add(duplicate)
    db.flush()
    return duplicate


# ---------------------------------------------------------------------------
# Photos
# ---------------------------------------------------------------------------


def _storage_root() -> Path:
    return Path(settings.STORAGE_DIR).resolve()


def photo_abspath(storage_key: str) -> Path:
    root = _storage_root()
    path = (root / storage_key).resolve()
    if not path.is_relative_to(root):
        raise AppError("Clé de stockage invalide.")
    return path


def _sniff_image(extension: str, data: bytes) -> bool:
    if extension in {".jpg", ".jpeg"}:
        return data[:3] == b"\xff\xd8\xff"
    if extension == ".png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    if extension == ".webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return False


def save_photo(db: Session, resume: Resume, upload: UploadFile) -> Resume:
    filename = upload.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in PHOTO_EXTENSIONS:
        supported = ", ".join(sorted(PHOTO_EXTENSIONS))
        raise UnsupportedMediaTypeError(
            f"Format d'image non pris en charge. Formats : {supported}"
        )
    data = upload.file.read(PHOTO_MAX_BYTES + 1)
    if len(data) > PHOTO_MAX_BYTES:
        raise PayloadTooLargeError("La photo dépasse la limite de 2 Mo.")
    if not data:
        raise AppError("Le fichier photo est vide.")
    if not _sniff_image(extension, data):
        raise UnsupportedMediaTypeError("Le contenu ne correspond pas à une image valide.")

    storage_key = f"users/{resume.user_id}/cv/{resume.id}/photo{extension}"
    destination = photo_abspath(storage_key)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(data)

    if resume.photo_storage_key and resume.photo_storage_key != storage_key:
        _remove_file(resume.photo_storage_key)
    resume.photo_storage_key = storage_key
    db.flush()
    return resume


def delete_photo(db: Session, resume: Resume) -> Resume:
    _remove_file(resume.photo_storage_key)
    resume.photo_storage_key = None
    db.flush()
    return resume


def photo_path(resume: Resume) -> Path:
    if not resume.photo_storage_key:
        raise NotFoundError("Aucune photo pour ce CV.")
    path = photo_abspath(resume.photo_storage_key)
    if not path.exists():
        raise NotFoundError("Aucune photo pour ce CV.")
    return path


def _remove_file(storage_key: str | None) -> None:
    if not storage_key:
        return
    try:
        photo_abspath(storage_key).unlink(missing_ok=True)
    except AppError:
        return


# ---------------------------------------------------------------------------
# Export and serialization
# ---------------------------------------------------------------------------


def export_bytes(resume: Resume, fmt: str) -> bytes:
    content = ResumeContent.model_validate(resume.content or {})
    photo = photo_path(resume) if resume.photo_storage_key else None
    if fmt == "pdf":
        return renderers.render_pdf(
            content,
            template_key=resume.template_key,
            accent_color=resume.accent_color,
            font_family=resume.font_family,
            font_size=resume.font_size,
            line_spacing=resume.line_spacing,
            language=resume.language,
            photo_path=photo,
        )
    if fmt == "docx":
        return renderers.render_docx(
            content,
            template_key=resume.template_key,
            accent_color=resume.accent_color,
            font_family=resume.font_family,
            font_size=resume.font_size,
            line_spacing=resume.line_spacing,
            language=resume.language,
            photo_path=photo,
        )
    raise AppError(f"Format d'export non pris en charge : {fmt}")


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value).strip("_").lower()
    return slug or "cv"


def download_filename(resume: Resume, fmt: str) -> str:
    return f"{_slug(resume.title)}_cv.{fmt}"


def resume_summary(resume: Resume) -> ResumeSummary:
    return ResumeSummary(
        id=str(resume.id),
        title=resume.title,
        template_key=resume.template_key,
        accent_color=resume.accent_color,
        status=resume.status,
        has_photo=bool(resume.photo_storage_key),
        updated_at=resume.updated_at,
    )


def resume_out(resume: Resume) -> ResumeOut:
    return ResumeOut(
        id=str(resume.id),
        title=resume.title,
        template_key=resume.template_key,
        accent_color=resume.accent_color,
        font_family=resume.font_family,
        font_size=resume.font_size,
        line_spacing=resume.line_spacing,
        language=resume.language,
        status=resume.status,
        has_photo=bool(resume.photo_storage_key),
        job_description=resume.job_description,
        content=ResumeContent.model_validate(resume.content or {}),
        created_at=resume.created_at,
        updated_at=resume.updated_at,
    )


# ---------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------


def _photo_ref_from_resume(resume: Resume) -> dict | None:
    """Create a photo reference for the snapshot (filename + mime, not full data).

    Stores a reference to the photo that already exists on filesystem.
    The actual photo data is accessed via the resume's photo_storage_key.
    """
    if not resume.photo_storage_key:
        return None

    # Extract filename from storage key
    # storage_key format: users/{user_id}/cv/{resume_id}/photo{extension}
    key_parts = resume.photo_storage_key.rsplit("/", 1)
    if len(key_parts) == 2:
        filename = key_parts[1]  # e.g., photo.png
    else:
        filename = resume.photo_storage_key

    # Determine mime type from extension
    extension = Path(filename).suffix.lower()
    mime = PHOTO_EXTENSIONS.get(extension.lstrip("."), "application/octet-stream")

    return {
        "filename": filename,
        "mime": mime,
        "storage_key": resume.photo_storage_key,
    }


def snapshot_resume(resume: Resume) -> dict:
    photo = _photo_ref_from_resume(resume)
    snapshot = ResumeSnapshot(
        title=resume.title,
        template_key=resume.template_key,
        accent_color=resume.accent_color,
        font_family=resume.font_family,
        font_size=resume.font_size,
        line_spacing=resume.line_spacing,
        language=resume.language,
        job_description=resume.job_description,
        content=ResumeContent.model_validate(resume.content or {}),
        status=resume.status,
    )
    result = snapshot.model_dump(mode="json")
    if photo is not None:
        result["photo"] = photo
    return result


def create_version(
    db: Session,
    *,
    resume: Resume,
    user_id: uuid.UUID | None,
    label: str = "",
    source: str = "manual",
) -> ResumeVersion:
    version = ResumeVersion(
        resume_id=resume.id,
        created_by=user_id,
        label=label,
        source=source,
        snapshot=snapshot_resume(resume),
    )
    db.add(version)
    db.flush()
    return version


def list_versions(db: Session, resume_id: uuid.UUID) -> list[ResumeVersion]:
    return list(
        db.execute(
            select(ResumeVersion)
            .where(ResumeVersion.resume_id == resume_id)
            .order_by(ResumeVersion.created_at.desc())
        )
        .scalars()
        .all()
    )


def get_version(
    db: Session, *, resume_id: uuid.UUID, version_id: uuid.UUID
) -> ResumeVersion:
    version = db.get(ResumeVersion, version_id)
    if version is None or version.resume_id != resume_id:
        raise NotFoundError("Version introuvable.")
    return version


def _remove_current_photo(db: Session, resume: Resume) -> None:
    """Remove the current photo from storage and reset the key."""
    if resume.photo_storage_key:
        _remove_file(resume.photo_storage_key)
        resume.photo_storage_key = None
        db.flush()


def restore_version(
    db: Session,
    *,
    resume: Resume,
    version: ResumeVersion,
    user_id: uuid.UUID | None,
) -> Resume:
    # Create new version before restoring
    create_version(
        db,
        resume=resume,
        user_id=user_id,
        label="Avant restauration",
        source="restore",
    )

    # Get snapshot data - handle both new (with photo) and old (without photo) formats
    snapshot_data = version.snapshot
    if isinstance(snapshot_data, dict):
        # New format: may contain "photo" key
        photo_info = snapshot_data.get("photo")
        if photo_info is not None:
            # Restore photo from snapshot
            extension = photo_info.get("mime", ".png")
            storage_key = f"users/{resume.user_id}/cv/{resume.id}/photo{extension}"
            # Actually, we need to write the base64 data back to storage
            import base64
            try:
                data = base64.b64decode(photo_info["data"])
                destination = photo_abspath(storage_key)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
                resume.photo_storage_key = storage_key
            except Exception:
                # If we can't restore the photo, just clear the key
                _remove_current_photo(db, resume)
        else:
            # No photo in snapshot - remove current photo (backward compatibility)
            _remove_current_photo(db, resume)
    else:
        # Old format without photo key - remove current photo
        _remove_current_photo(db, resume)

    snapshot = ResumeSnapshot.model_validate(snapshot_data)
    resume.title = snapshot.title
    resume.template_key = snapshot.template_key
    resume.accent_color = snapshot.accent_color
    resume.font_family = snapshot.font_family
    resume.font_size = snapshot.font_size
    resume.line_spacing = snapshot.line_spacing
    resume.language = snapshot.language
    resume.job_description = snapshot.job_description
    resume.content = snapshot.content.model_dump(mode="json")
    resume.status = snapshot.status
    db.flush()
    return resume


def delete_version(db: Session, version: ResumeVersion) -> None:
    db.delete(version)
    db.flush()


def version_summary(version: ResumeVersion) -> ResumeVersionSummary:
    return ResumeVersionSummary(
        id=str(version.id),
        label=version.label,
        source=version.source,
        created_at=version.created_at,
    )


def version_out(version: ResumeVersion) -> ResumeVersionOut:
    return ResumeVersionOut(
        id=str(version.id),
        label=version.label,
        source=version.source,
        created_at=version.created_at,
        snapshot=ResumeSnapshot.model_validate(version.snapshot),
    )


# ---------------------------------------------------------------------------
# Share / public
# ---------------------------------------------------------------------------


def share_state(resume: Resume) -> ShareState:
    return ShareState(enabled=bool(resume.share_token), token=resume.share_token)


def enable_share(db: Session, resume: Resume) -> ShareState:
    if not resume.share_token:
        resume.share_token = secrets.token_urlsafe(24)
        db.flush()
    return share_state(resume)


def disable_share(db: Session, resume: Resume) -> None:
    resume.share_token = None
    db.flush()


def get_public_resume(db: Session, token: str) -> Resume:
    if not token:
        raise NotFoundError("CV introuvable.")
    resume = db.execute(
        select(Resume).where(Resume.share_token == token)
    ).scalar_one_or_none()
    if resume is None:
        raise NotFoundError("CV introuvable.")
    return resume


def public_resume_out(resume: Resume) -> PublicResumeOut:
    return PublicResumeOut(
        title=resume.title,
        template_key=resume.template_key,
        accent_color=resume.accent_color,
        font_family=resume.font_family,
        font_size=resume.font_size,
        line_spacing=resume.line_spacing,
        language=resume.language,
        content=ResumeContent.model_validate(resume.content or {}),
        has_photo=bool(resume.photo_storage_key),
        updated_at=resume.updated_at,
    )


# ---------------------------------------------------------------------------
# Comments
# ---------------------------------------------------------------------------


def _author_name(db: Session, author_id: uuid.UUID) -> str:
    author = db.get(User, author_id)
    if author is None:
        return ""
    return author.full_name or author.email


def comment_out(db: Session, comment: ResumeComment) -> ResumeCommentOut:
    return ResumeCommentOut(
        id=str(comment.id),
        resume_id=str(comment.resume_id),
        author_id=str(comment.author_id),
        author_name=_author_name(db, comment.author_id),
        section_key=comment.section_key,
        body=comment.body,
        resolved=comment.resolved,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
    )


def list_comments(db: Session, resume_id: uuid.UUID) -> list[ResumeComment]:
    return list(
        db.execute(
            select(ResumeComment)
            .where(ResumeComment.resume_id == resume_id)
            .order_by(ResumeComment.created_at.asc())
        )
        .scalars()
        .all()
    )


def create_comment(
    db: Session,
    *,
    resume_id: uuid.UUID,
    author_id: uuid.UUID,
    payload: ResumeCommentCreate,
) -> ResumeComment:
    comment = ResumeComment(
        resume_id=resume_id,
        author_id=author_id,
        section_key=payload.section_key,
        body=payload.body,
        resolved=False,
    )
    db.add(comment)
    db.flush()
    return comment


def get_comment(db: Session, comment_id: uuid.UUID) -> ResumeComment:
    comment = db.get(ResumeComment, comment_id)
    if comment is None:
        raise NotFoundError("Commentaire introuvable.")
    return comment


def update_comment(
    db: Session,
    *,
    user_id: uuid.UUID,
    comment_id: uuid.UUID,
    payload: ResumeCommentUpdate,
) -> ResumeComment:
    comment = get_comment(db, comment_id)
    resume = get_resume(
        db, user_id=user_id, resume_id=comment.resume_id, allow_collaborator=True
    )
    if comment.author_id != user_id and resume.user_id != user_id:
        raise ForbiddenError("Seul l'auteur ou le propriétaire peut modifier ce commentaire.")
    data = payload.model_dump(exclude_unset=True)
    if data.get("body") is not None:
        comment.body = data["body"]
    if data.get("resolved") is not None:
        comment.resolved = data["resolved"]
    db.flush()
    return comment


def delete_comment(
    db: Session, *, user_id: uuid.UUID, comment_id: uuid.UUID
) -> None:
    comment = get_comment(db, comment_id)
    resume = get_resume(
        db, user_id=user_id, resume_id=comment.resume_id, allow_collaborator=True
    )
    if comment.author_id != user_id and resume.user_id != user_id:
        raise ForbiddenError("Seul l'auteur ou le propriétaire peut supprimer ce commentaire.")
    db.delete(comment)
    db.flush()


# ---------------------------------------------------------------------------
# Collaborators
# ---------------------------------------------------------------------------


def collaborator_out(
    collaborator: ResumeCollaborator, user: User
) -> ResumeCollaboratorOut:
    return ResumeCollaboratorOut(
        id=str(collaborator.id),
        user_id=str(collaborator.user_id),
        email=user.email,
        full_name=user.full_name or "",
        role=collaborator.role,
        created_at=collaborator.created_at,
    )


def list_collaborators(
    db: Session, resume_id: uuid.UUID
) -> list[ResumeCollaboratorOut]:
    rows = db.execute(
        select(ResumeCollaborator, User)
        .join(User, User.id == ResumeCollaborator.user_id)
        .where(ResumeCollaborator.resume_id == resume_id)
        .order_by(ResumeCollaborator.created_at.asc())
    ).all()
    return [collaborator_out(collaborator, user) for collaborator, user in rows]


def add_collaborator(
    db: Session, *, resume: Resume, payload: ResumeCollaboratorCreate
) -> ResumeCollaboratorOut:
    email = payload.email.strip().lower()
    user = db.execute(
        select(User).where(func.lower(User.email) == email)
    ).scalar_one_or_none()
    if user is None:
        raise NotFoundError("Utilisateur introuvable.")
    if user.id == resume.user_id:
        raise ConflictError("Le propriétaire ne peut pas être collaborateur.")
    existing = _get_collaborator(db, resume_id=resume.id, user_id=user.id)
    if existing is not None:
        raise ConflictError("Cet utilisateur est déjà collaborateur.")
    collaborator = ResumeCollaborator(
        resume_id=resume.id, user_id=user.id, role=payload.role
    )
    db.add(collaborator)
    db.flush()
    return collaborator_out(collaborator, user)


def remove_collaborator(
    db: Session, *, resume_id: uuid.UUID, user_id: uuid.UUID
) -> None:
    collaborator = _get_collaborator(db, resume_id=resume_id, user_id=user_id)
    if collaborator is None:
        raise NotFoundError("Collaborateur introuvable.")
    db.delete(collaborator)
    db.flush()


# ---------------------------------------------------------------------------
# Cover letters
# ---------------------------------------------------------------------------


def compute_letter_status(body: str, recipient_name: str, job_title: str) -> str:
    if body.strip() and recipient_name.strip() and job_title.strip():
        return "complete"
    return "draft"


def list_cover_letters(db: Session, user_id: uuid.UUID) -> list[CoverLetter]:
    return list(
        db.execute(
            select(CoverLetter)
            .where(CoverLetter.user_id == user_id)
            .order_by(CoverLetter.updated_at.desc())
        )
        .scalars()
        .all()
    )


def get_cover_letter(db: Session, *, user_id: uuid.UUID, letter_id: uuid.UUID) -> CoverLetter:
    letter = db.get(CoverLetter, letter_id)
    if letter is None or letter.user_id != user_id:
        raise NotFoundError("Lettre introuvable.")
    return letter


def create_cover_letter(
    db: Session,
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None,
    payload: CoverLetterCreate,
) -> CoverLetter:
    resume = None
    if payload.resume_id is not None:
        # Scoped: a foreign (or unknown) resume is indistinguishable from missing.
        resume = get_resume(db, user_id=user_id, resume_id=payload.resume_id)
    # Explicit client language wins; otherwise inherit the linked resume's language.
    language = payload.language
    if resume is not None and "language" not in payload.model_fields_set:
        if resume.language == "en":
            language = "en"
        elif resume.language == "fr":
            language = "fr"
    letter = CoverLetter(
        user_id=user_id,
        organization_id=organization_id,
        resume_id=payload.resume_id,
        title=payload.title,
        recipient_name=payload.recipient_name,
        recipient_company=payload.recipient_company,
        recipient_address=payload.recipient_address,
        job_title=payload.job_title,
        city=payload.city,
        body=payload.body,
        template_key=payload.template_key,
        accent_color=payload.accent_color,
        font_family=payload.font_family,
        font_size=payload.font_size,
        line_spacing=payload.line_spacing,
        language=language,
        status=compute_letter_status(payload.body, payload.recipient_name, payload.job_title),
    )
    db.add(letter)
    db.flush()
    return letter


_LETTER_FIELDS = (
    "title",
    "recipient_name",
    "recipient_company",
    "recipient_address",
    "job_title",
    "city",
    "body",
    "template_key",
    "accent_color",
    "font_family",
    "font_size",
    "line_spacing",
    "language",
)


def update_cover_letter(
    db: Session, letter: CoverLetter, payload: CoverLetterUpdate
) -> CoverLetter:
    data = payload.model_dump(exclude_unset=True)
    if "resume_id" in data:
        resume_id = data["resume_id"]
        if resume_id is not None:
            get_resume(db, user_id=letter.user_id, resume_id=resume_id)
        letter.resume_id = resume_id
    for key in _LETTER_FIELDS:
        value = data.get(key)
        if value is not None:
            setattr(letter, key, value)
    letter.status = compute_letter_status(letter.body, letter.recipient_name, letter.job_title)
    db.flush()
    return letter


def delete_cover_letter(db: Session, letter: CoverLetter) -> None:
    db.delete(letter)
    db.flush()


def duplicate_cover_letter(db: Session, letter: CoverLetter) -> CoverLetter:
    resume_id = letter.resume_id
    if resume_id is not None:
        try:
            get_resume(db, user_id=letter.user_id, resume_id=resume_id)
        except NotFoundError:
            resume_id = None
    duplicate = CoverLetter(
        user_id=letter.user_id,
        organization_id=letter.organization_id,
        resume_id=resume_id,
        title=f"{letter.title} (copie)"[:120],
        recipient_name=letter.recipient_name,
        recipient_company=letter.recipient_company,
        recipient_address=letter.recipient_address,
        job_title=letter.job_title,
        city=letter.city,
        body=letter.body,
        template_key=letter.template_key,
        accent_color=letter.accent_color,
        font_family=letter.font_family,
        font_size=letter.font_size,
        line_spacing=letter.line_spacing,
        language=letter.language,
        status=letter.status,
    )
    db.add(duplicate)
    db.flush()
    return duplicate


def linked_basics(db: Session, letter: CoverLetter) -> Basics | None:
    if letter.resume_id is None:
        return None
    resume = get_resume(db, user_id=letter.user_id, resume_id=letter.resume_id)
    content = ResumeContent.model_validate(resume.content or {})
    return content.basics


def export_letter_bytes(
    letter: CoverLetter, fmt: str, basics: Basics | None = None
) -> bytes:
    fields = {
        "recipient_name": letter.recipient_name,
        "recipient_company": letter.recipient_company,
        "recipient_address": letter.recipient_address,
        "job_title": letter.job_title,
        "city": letter.city,
        "body": letter.body,
        "basics": basics,
        "template_key": letter.template_key,
        "accent_color": letter.accent_color,
        "font_family": letter.font_family,
        "font_size": letter.font_size,
        "line_spacing": letter.line_spacing,
        "language": letter.language,
    }
    if fmt == "pdf":
        return renderers.render_letter_pdf(**fields)  # type: ignore[arg-type]
    if fmt == "docx":
        return renderers.render_letter_docx(**fields)  # type: ignore[arg-type]
    raise AppError(f"Format d'export non pris en charge : {fmt}")


def letter_download_filename(letter: CoverLetter, fmt: str) -> str:
    return f"{_slug(letter.title)}_lettre.{fmt}"


def cover_letter_summary(letter: CoverLetter) -> CoverLetterSummary:
    return CoverLetterSummary(
        id=str(letter.id),
        title=letter.title,
        job_title=letter.job_title,
        updated_at=letter.updated_at,
    )


def cover_letter_out(letter: CoverLetter) -> CoverLetterOut:
    return CoverLetterOut(
        id=str(letter.id),
        title=letter.title,
        recipient_name=letter.recipient_name,
        recipient_company=letter.recipient_company,
        recipient_address=letter.recipient_address,
        job_title=letter.job_title,
        city=letter.city,
        body=letter.body,
        resume_id=str(letter.resume_id) if letter.resume_id else None,
        template_key=letter.template_key,
        accent_color=letter.accent_color,
        font_family=letter.font_family,
        font_size=letter.font_size,
        line_spacing=letter.line_spacing,
        language=letter.language,
        status=letter.status,
        created_at=letter.created_at,
        updated_at=letter.updated_at,
    )
