import base64
import secrets
import tempfile
import uuid
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import quote, urlencode, urlparse

import httpx
from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user
from app.core.errors import (
    AppError,
    PayloadTooLargeError,
    ServiceUnavailableError,
    UnsupportedMediaTypeError,
)
from app.db.session import get_db
from app.modules.audit import service as audit_service
from app.modules.cv import ai_service, analysis, renderers, service
from app.modules.cv.schemas import (
    AiSuggestRequest,
    AiSuggestResponse,
    AnalysisOut,
    AnalysisRequest,
    Basics,
    CoachRequest,
    CoachResponse,
    CoverLetterCreate,
    CoverLetterOut,
    CoverLetterSummary,
    CoverLetterUpdate,
    ImportResult,
    LinkedInAuthorizeOut,
    LinkedInCallbackRequest,
    LinkedInImportOut,
    LinkedInImportRequest,
    PublicResumeOut,
    ResumeCollaboratorCreate,
    ResumeCollaboratorOut,
    ResumeCommentCreate,
    ResumeCommentOut,
    ResumeCommentUpdate,
    ResumeContent,
    ResumeCreate,
    ResumeOut,
    ResumeSummary,
    ResumeUpdate,
    ResumeVersionCreate,
    ResumeVersionOut,
    ResumeVersionSummary,
    RewriteRequest,
    RewriteResponse,
    ShareState,
    TemplateOut,
    TranslateRequest,
    TranslateResponse,
)
from app.modules.users.models import User
from app.services.cv_import import parse_resume
from app.services.extraction import PHOTO_MAX_BYTES, extract_blocks, extract_photo

router = APIRouter()

IMPORT_EXTENSIONS = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg"}
IMPORT_MAX_BYTES = 20 * 1024 * 1024

_LINKEDIN_AUTH_URL = "https://www.linkedin.com/oauth/v2/authorization"
_LINKEDIN_TOKEN_URL = "https://www.linkedin.com/oauth/v2/accessToken"
_LINKEDIN_USERINFO_URL = "https://api.linkedin.com/v2/userinfo"
_LINKEDIN_SCOPE = "openid profile email"
_PICTURE_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
}


class _LinkedInUpstreamError(AppError):
    status_code = status.HTTP_502_BAD_GATEWAY
    code = "linkedin_upstream_error"


def _linkedin_configured() -> bool:
    return bool(settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET)


def _fetch_linkedin_picture(
    client: httpx.Client, url: str
) -> tuple[str, str] | None:
    """Best-effort profile picture download: base64 + extension, or None."""
    try:
        response = client.get(url)
        content_type = (
            (response.headers.get("content-type") or "").split(";")[0].strip().lower()
        )
        data = response.content or b""
        if response.status_code != 200 or not content_type.startswith("image/"):
            return None
        if not data or len(data) > PHOTO_MAX_BYTES:
            return None
        extension = _PICTURE_TYPES.get(content_type) or Path(
            urlparse(url).path
        ).suffix.lstrip(".").lower()
        if not extension:
            return None
        return base64.b64encode(data).decode("ascii"), extension
    except Exception:  # noqa: BLE001 - la photo est optionnelle pour l'import
        return None


@router.get("/templates", response_model=list[TemplateOut])
def list_templates(
    _: Annotated[User, Depends(get_current_user)],
) -> list[TemplateOut]:
    return [
        TemplateOut(
            key=key,
            name=str(meta["name"]),
            description=str(meta["description"]),
            family=str(meta["family"]),  # type: ignore[arg-type]
            default_accent=str(meta["default_accent"]),
            default_font=str(meta["default_font"]),  # type: ignore[arg-type]
            supports_photo=bool(meta["supports_photo"]),
            circular_photo=bool(meta["circular_photo"]),
        )
        for key, meta in renderers.TEMPLATES.items()
    ]


@router.post("/analysis", response_model=AnalysisOut)
def analyze_resume(
    payload: AnalysisRequest,
    _: Annotated[User, Depends(get_current_user)],
) -> AnalysisOut:
    return analysis.analyze_content(
        payload.content,
        job_description=payload.job_description,
        language=payload.language,
    )


@router.post(
    "/ai/suggest",
    response_model=AiSuggestResponse,
    response_model_exclude_unset=True,
)
def suggest_ai(
    payload: AiSuggestRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> AiSuggestResponse:
    return ai_service.suggest(db, user, payload)


@router.post("/ai/coach", response_model=CoachResponse)
def coach_ai(
    payload: CoachRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CoachResponse:
    return ai_service.coach(db, user, payload)


@router.post("/resumes/{resume_id}/translate", response_model=TranslateResponse)
def translate_resume(
    resume_id: uuid.UUID,
    payload: TranslateRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TranslateResponse:
    return ai_service.translate(db, user, resume_id, payload.target_language)


@router.post("/resumes/{resume_id}/rewrite", response_model=RewriteResponse)
def rewrite_resume(
    resume_id: uuid.UUID,
    payload: RewriteRequest,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RewriteResponse:
    return ai_service.rewrite(db, user, resume_id, payload)


@router.get("/resumes", response_model=list[ResumeSummary])
def list_resumes(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeSummary]:
    return [service.resume_summary(resume) for resume in service.list_resumes(db, user.id)]


@router.post("/resumes", response_model=ResumeOut, status_code=status.HTTP_201_CREATED)
def create_resume(
    payload: ResumeCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.create_resume(
        db,
        user_id=user.id,
        organization_id=service.primary_organization_id(db, user.id),
        payload=payload,
    )
    audit_service.record(
        db,
        action="cv.create",
        resource_type="resume",
        resource_id=str(resume.id),
        organization_id=resume.organization_id,
        actor_id=user.id,
    )
    return service.resume_out(resume)


@router.get("/resumes/{resume_id}", response_model=ResumeOut)
def read_resume(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    return service.resume_out(resume)


@router.patch("/resumes/{resume_id}", response_model=ResumeOut)
def update_resume(
    resume_id: uuid.UUID,
    payload: ResumeUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(
        db,
        user_id=user.id,
        resume_id=resume_id,
        allow_collaborator=True,
        write=True,
    )
    service.update_resume(db, resume, payload)
    return service.resume_out(resume)


@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    organization_id = resume.organization_id
    service.delete_resume(db, resume)
    audit_service.record(
        db,
        action="cv.delete",
        resource_type="resume",
        resource_id=str(resume_id),
        organization_id=organization_id,
        actor_id=user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/resumes/{resume_id}/duplicate",
    response_model=ResumeOut,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_resume(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    duplicate = service.duplicate_resume(db, resume)
    return service.resume_out(duplicate)


@router.post("/resumes/{resume_id}/photo", response_model=ResumeOut)
def upload_photo(
    resume_id: uuid.UUID,
    file: Annotated[UploadFile, File()],
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True, write=True
    )
    service.save_photo(db, resume, file)
    return service.resume_out(resume)


@router.delete("/resumes/{resume_id}/photo", response_model=ResumeOut)
def remove_photo(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True, write=True
    )
    service.delete_photo(db, resume)
    return service.resume_out(resume)


@router.get("/resumes/{resume_id}/photo")
def read_photo(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    path = service.photo_path(resume)
    media_type = service.PHOTO_EXTENSIONS.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=f"photo{path.suffix}")


@router.get("/resumes/{resume_id}/export")
def export_resume(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    fmt: Annotated[Literal["pdf", "docx"], Query(alias="format")] = "pdf",
) -> Response:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    data = service.export_bytes(resume, fmt)
    audit_service.record(
        db,
        action="cv.export",
        resource_type="resume",
        resource_id=str(resume.id),
        organization_id=resume.organization_id,
        actor_id=user.id,
        meta={"format": fmt},
    )
    return Response(
        content=data,
        media_type=service.EXPORT_TYPES[fmt],
        headers={
            "Content-Disposition": (
                f'attachment; filename="{service.download_filename(resume, fmt)}"'
            )
        },
    )


@router.get(
    "/resumes/{resume_id}/versions", response_model=list[ResumeVersionSummary]
)
def list_versions(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeVersionSummary]:
    service.get_resume(db, user_id=user.id, resume_id=resume_id, allow_collaborator=True)
    return [
        service.version_summary(version)
        for version in service.list_versions(db, resume_id)
    ]


@router.post(
    "/resumes/{resume_id}/versions",
    response_model=ResumeVersionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_version(
    resume_id: uuid.UUID,
    payload: ResumeVersionCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersionOut:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, write=True
    )
    version = service.create_version(
        db,
        resume=resume,
        user_id=user.id,
        label=payload.label,
        source=payload.source,
    )
    return service.version_out(version)


@router.get(
    "/resumes/{resume_id}/versions/{version_id}", response_model=ResumeVersionOut
)
def read_version(
    resume_id: uuid.UUID,
    version_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeVersionOut:
    service.get_resume(db, user_id=user.id, resume_id=resume_id, allow_collaborator=True)
    version = service.get_version(db, resume_id=resume_id, version_id=version_id)
    return service.version_out(version)


@router.post(
    "/resumes/{resume_id}/versions/{version_id}/restore",
    response_model=ResumeOut,
)
def restore_version(
    resume_id: uuid.UUID,
    version_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeOut:
    resume = service.get_resume(
        db, user_id=user.id, resume_id=resume_id, write=True
    )
    version = service.get_version(db, resume_id=resume_id, version_id=version_id)
    service.restore_version(db, resume=resume, version=version, user_id=user.id)
    return service.resume_out(resume)


@router.delete(
    "/resumes/{resume_id}/versions/{version_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_version(
    resume_id: uuid.UUID,
    version_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    service.get_resume(db, user_id=user.id, resume_id=resume_id, write=True)
    version = service.get_version(db, resume_id=resume_id, version_id=version_id)
    service.delete_version(db, version)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/resumes/{resume_id}/share", response_model=ShareState)
def read_share(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ShareState:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    return service.share_state(resume)


@router.post("/resumes/{resume_id}/share", response_model=ShareState)
def create_share(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ShareState:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    return service.enable_share(db, resume)


@router.delete(
    "/resumes/{resume_id}/share", status_code=status.HTTP_204_NO_CONTENT
)
def revoke_share(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    service.disable_share(db, resume)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/public/{token}", response_model=PublicResumeOut)
def read_public_resume(
    token: str,
    db: Annotated[Session, Depends(get_db)],
) -> PublicResumeOut:
    resume = service.get_public_resume(db, token)
    return service.public_resume_out(resume)


@router.get("/public/{token}/photo")
def read_public_photo(
    token: str,
    db: Annotated[Session, Depends(get_db)],
) -> FileResponse:
    resume = service.get_public_resume(db, token)
    path = service.photo_path(resume)
    media_type = service.PHOTO_EXTENSIONS.get(path.suffix.lower(), "application/octet-stream")
    return FileResponse(path, media_type=media_type, filename=f"photo{path.suffix}")


@router.get(
    "/resumes/{resume_id}/comments", response_model=list[ResumeCommentOut]
)
def list_comments(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeCommentOut]:
    service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    return [
        service.comment_out(db, comment)
        for comment in service.list_comments(db, resume_id)
    ]


@router.post(
    "/resumes/{resume_id}/comments",
    response_model=ResumeCommentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_comment(
    resume_id: uuid.UUID,
    payload: ResumeCommentCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeCommentOut:
    service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    comment = service.create_comment(
        db, resume_id=resume_id, author_id=user.id, payload=payload
    )
    return service.comment_out(db, comment)


@router.patch("/comments/{comment_id}", response_model=ResumeCommentOut)
def update_comment(
    comment_id: uuid.UUID,
    payload: ResumeCommentUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeCommentOut:
    comment = service.update_comment(
        db, user_id=user.id, comment_id=comment_id, payload=payload
    )
    return service.comment_out(db, comment)


@router.delete("/comments/{comment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_comment(
    comment_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    service.delete_comment(db, user_id=user.id, comment_id=comment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/resumes/{resume_id}/collaborators",
    response_model=list[ResumeCollaboratorOut],
)
def list_collaborators(
    resume_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[ResumeCollaboratorOut]:
    service.get_resume(
        db, user_id=user.id, resume_id=resume_id, allow_collaborator=True
    )
    return service.list_collaborators(db, resume_id)


@router.post(
    "/resumes/{resume_id}/collaborators",
    response_model=ResumeCollaboratorOut,
    status_code=status.HTTP_201_CREATED,
)
def add_collaborator(
    resume_id: uuid.UUID,
    payload: ResumeCollaboratorCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> ResumeCollaboratorOut:
    resume = service.get_resume(db, user_id=user.id, resume_id=resume_id)
    return service.add_collaborator(db, resume=resume, payload=payload)


@router.delete(
    "/resumes/{resume_id}/collaborators/{collaborator_user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_collaborator(
    resume_id: uuid.UUID,
    collaborator_user_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    service.get_resume(db, user_id=user.id, resume_id=resume_id)
    service.remove_collaborator(
        db, resume_id=resume_id, user_id=collaborator_user_id
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/import", response_model=ImportResult)
def import_resume(
    _: Annotated[User, Depends(get_current_user)],
    file: Annotated[UploadFile, File()],
) -> ImportResult:
    extension = Path(file.filename or "").suffix.lower()
    if extension not in IMPORT_EXTENSIONS:
        supported = ", ".join(sorted(IMPORT_EXTENSIONS))
        raise UnsupportedMediaTypeError(
            f"Format non pris en charge. Formats acceptés : {supported}"
        )
    data = file.file.read(IMPORT_MAX_BYTES + 1)
    if len(data) > IMPORT_MAX_BYTES:
        raise PayloadTooLargeError("Le fichier dépasse la limite de 20 Mo.")
    if not data:
        raise AppError("Le fichier est vide.")
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / f"import{extension}"
        path.write_bytes(data)
        try:
            blocks = extract_blocks(path, extension)
        except UnsupportedMediaTypeError:
            raise
        except Exception as exc:  # noqa: BLE001 - extraction failure
            raise AppError(
                "Impossible d'extraire le contenu du fichier."
            ) from exc
        try:
            photo = extract_photo(path, extension)
        except Exception:  # noqa: BLE001 - photo is optional for import
            photo = None
    result = parse_resume(blocks)
    if not result.warnings and not any(block.text.strip() for block in blocks):
        result.warnings.append(
            "Aucun texte détecté (OCR indisponible ou document vide)."
        )
    if photo is not None:
        result.photo_base64 = base64.b64encode(photo[0]).decode("ascii")
        result.photo_extension = photo[1]
    return result


@router.get("/import/linkedin/authorize", response_model=LinkedInAuthorizeOut)
def linkedin_authorize(
    _: Annotated[User, Depends(get_current_user)],
) -> LinkedInAuthorizeOut:
    if not _linkedin_configured():
        return LinkedInAuthorizeOut(configured=False, authorize_url=None)
    params = {
        "response_type": "code",
        "client_id": settings.LINKEDIN_CLIENT_ID,
        "redirect_uri": settings.LINKEDIN_REDIRECT_URI,
        "scope": _LINKEDIN_SCOPE,
        "state": secrets.token_urlsafe(24),
    }
    authorize_url = f"{_LINKEDIN_AUTH_URL}?{urlencode(params, quote_via=quote)}"
    return LinkedInAuthorizeOut(configured=True, authorize_url=authorize_url)


@router.post("/import/linkedin/callback", response_model=ImportResult)
def linkedin_callback(
    payload: LinkedInCallbackRequest,
    _: Annotated[User, Depends(get_current_user)],
) -> ImportResult:
    if not _linkedin_configured():
        raise ServiceUnavailableError("LinkedIn OAuth n'est pas configuré.")
    redirect_uri = payload.redirect_uri or settings.LINKEDIN_REDIRECT_URI
    token_data = {
        "grant_type": "authorization_code",
        "code": payload.code,
        "client_id": settings.LINKEDIN_CLIENT_ID,
        "client_secret": settings.LINKEDIN_CLIENT_SECRET,
        "redirect_uri": redirect_uri,
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            token_response = client.post(_LINKEDIN_TOKEN_URL, data=token_data)
            if token_response.status_code >= 400:
                raise _LinkedInUpstreamError(
                    "La connexion à LinkedIn a échoué. Réessayez ou importez votre CV PDF."
                )
            access_token = token_response.json().get("access_token")
            if not access_token:
                raise _LinkedInUpstreamError(
                    "Réponse LinkedIn invalide : jeton d'accès manquant."
                )
            profile_response = client.get(
                _LINKEDIN_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if profile_response.status_code >= 400:
                raise _LinkedInUpstreamError(
                    "Impossible de récupérer le profil LinkedIn. "
                    "Réessayez ou importez votre CV PDF."
                )
            profile = profile_response.json()
            picture = None
            picture_url = profile.get("picture")
            if picture_url:
                picture = _fetch_linkedin_picture(client, str(picture_url))
    except AppError:
        raise
    except Exception as exc:  # noqa: BLE001 - any transport/parsing failure
        raise _LinkedInUpstreamError(
            "La connexion à LinkedIn a échoué. Réessayez ou importez votre CV PDF."
        ) from exc

    name = str(profile.get("name") or "").strip()
    first_name = str(profile.get("given_name") or "").strip()
    last_name = str(
        profile.get("family_name") or profile.get("last_name") or ""
    ).strip()
    if not first_name and name:
        parts = name.split()
        first_name = parts[0]
        last_name = last_name or " ".join(parts[1:])
    if not name:
        name = " ".join(part for part in (first_name, last_name) if part).strip()
    headline = str(profile.get("headline") or name).strip()

    content = ResumeContent(
        basics=Basics(
            first_name=first_name[:255],
            last_name=last_name[:255],
            email=str(profile.get("email") or "").strip()[:255],
            headline=headline[:255],
        )
    )
    result = ImportResult(
        content=content,
        warnings=[
            "Import LinkedIn partiel : les expériences, formations et compétences "
            "ne sont pas fournies par l'API. Complétez-les ou importez votre CV PDF."
        ],
    )
    if picture is not None:
        result.photo_base64, result.photo_extension = picture
    return result


@router.post("/import/linkedin", response_model=LinkedInImportOut)
def import_linkedin(
    payload: LinkedInImportRequest,
    _: Annotated[User, Depends(get_current_user)],
) -> LinkedInImportOut:
    host = (urlparse(payload.url).hostname or "").lower()
    if host != "linkedin.com" and not host.endswith(".linkedin.com"):
        raise AppError("L'URL doit pointer vers un profil LinkedIn.")
    return LinkedInImportOut(
        mode="pdf_required",
        instructions=(
            "Sur LinkedIn, ouvrez votre profil, cliquez sur « Plus » puis "
            "« Enregistrer au format PDF ». Importez ensuite ce PDF ici : "
            "il sera converti en brouillon éditable."
        ),
    )


@router.get("/cover-letters", response_model=list[CoverLetterSummary])
def list_cover_letters(
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[CoverLetterSummary]:
    return [
        service.cover_letter_summary(letter)
        for letter in service.list_cover_letters(db, user.id)
    ]


@router.post(
    "/cover-letters", response_model=CoverLetterOut, status_code=status.HTTP_201_CREATED
)
def create_cover_letter(
    payload: CoverLetterCreate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CoverLetterOut:
    letter = service.create_cover_letter(
        db,
        user_id=user.id,
        organization_id=service.primary_organization_id(db, user.id),
        payload=payload,
    )
    audit_service.record(
        db,
        action="cv.cover_letter.create",
        resource_type="cover_letter",
        resource_id=str(letter.id),
        organization_id=letter.organization_id,
        actor_id=user.id,
    )
    return service.cover_letter_out(letter)


@router.get("/cover-letters/{letter_id}", response_model=CoverLetterOut)
def read_cover_letter(
    letter_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CoverLetterOut:
    letter = service.get_cover_letter(db, user_id=user.id, letter_id=letter_id)
    return service.cover_letter_out(letter)


@router.patch("/cover-letters/{letter_id}", response_model=CoverLetterOut)
def update_cover_letter(
    letter_id: uuid.UUID,
    payload: CoverLetterUpdate,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CoverLetterOut:
    letter = service.get_cover_letter(db, user_id=user.id, letter_id=letter_id)
    service.update_cover_letter(db, letter, payload)
    return service.cover_letter_out(letter)


@router.delete("/cover-letters/{letter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cover_letter(
    letter_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    letter = service.get_cover_letter(db, user_id=user.id, letter_id=letter_id)
    organization_id = letter.organization_id
    service.delete_cover_letter(db, letter)
    audit_service.record(
        db,
        action="cv.cover_letter.delete",
        resource_type="cover_letter",
        resource_id=str(letter_id),
        organization_id=organization_id,
        actor_id=user.id,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/cover-letters/{letter_id}/duplicate",
    response_model=CoverLetterOut,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_cover_letter(
    letter_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> CoverLetterOut:
    letter = service.get_cover_letter(db, user_id=user.id, letter_id=letter_id)
    duplicate = service.duplicate_cover_letter(db, letter)
    return service.cover_letter_out(duplicate)


@router.get("/cover-letters/{letter_id}/export")
def export_cover_letter(
    letter_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
    fmt: Annotated[Literal["pdf", "docx"], Query(alias="format")] = "pdf",
) -> Response:
    letter = service.get_cover_letter(db, user_id=user.id, letter_id=letter_id)
    basics = service.linked_basics(db, letter)
    data = service.export_letter_bytes(letter, fmt, basics=basics)
    audit_service.record(
        db,
        action="cv.cover_letter.export",
        resource_type="cover_letter",
        resource_id=str(letter.id),
        organization_id=letter.organization_id,
        actor_id=user.id,
        meta={"format": fmt},
    )
    return Response(
        content=data,
        media_type=service.EXPORT_TYPES[fmt],
        headers={
            "Content-Disposition": (
                f'attachment; filename="{service.letter_download_filename(letter, fmt)}"'
            )
        },
    )
