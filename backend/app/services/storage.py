import hashlib
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from starlette.datastructures import UploadFile

from app.core.config import settings
from app.core.errors import (
    AppError,
    NotFoundError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)

SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".csv": "text/csv",
}

_READ_CHUNK = 1024 * 1024


@dataclass(frozen=True)
class StoredFile:
    storage_key: str
    size_bytes: int
    checksum: str
    extension: str
    mime_type: str


def _root() -> Path:
    root = settings.storage_path.resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def resolve_path(storage_key: str) -> Path:
    root = _root()
    candidate = (root / storage_key).resolve()
    if candidate != root and root not in candidate.parents:
        raise NotFoundError("Invalid storage key")
    if not candidate.is_file():
        raise NotFoundError("Stored file not found")
    return candidate


def delete_file(storage_key: str) -> None:
    try:
        path = resolve_path(storage_key)
    except NotFoundError:
        return
    path.unlink(missing_ok=True)


def _zip_contains(path: Path, prefix: str) -> bool:
    try:
        with zipfile.ZipFile(path) as archive:
            return any(name.startswith(prefix) for name in archive.namelist())
    except zipfile.BadZipFile:
        return False


def _validate_content(extension: str, path: Path, head: bytes) -> None:
    if extension == ".pdf":
        if not head.startswith(b"%PDF"):
            raise UnsupportedMediaTypeError("File content is not a valid PDF")
        return
    if extension == ".docx":
        if not _zip_contains(path, "word/"):
            raise UnsupportedMediaTypeError("File content is not a valid DOCX document")
        return
    if extension == ".xlsx":
        if not _zip_contains(path, "xl/"):
            raise UnsupportedMediaTypeError("File content is not a valid XLSX workbook")
        return
    if extension == ".csv":
        if b"\x00" in head:
            raise UnsupportedMediaTypeError("File content is not a valid CSV file")
        return


def save_upload(
    upload: UploadFile,
    *,
    organization_id: uuid.UUID,
    document_id: uuid.UUID,
    version_id: uuid.UUID,
) -> StoredFile:
    filename = upload.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise UnsupportedMediaTypeError(
            f"Unsupported file type '{extension or 'unknown'}'. Supported: {supported}"
        )

    storage_key = (
        f"organizations/{organization_id}/documents/{document_id}/{version_id}{extension}"
    )
    destination = _root() / storage_key
    destination.parent.mkdir(parents=True, exist_ok=True)

    limit = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    hasher = hashlib.sha256()
    size = 0
    head = b""

    try:
        with destination.open("wb") as target:
            while chunk := upload.file.read(_READ_CHUNK):
                if not head:
                    head = chunk[:16]
                size += len(chunk)
                if size > limit:
                    raise PayloadTooLargeError(
                        f"File exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB limit"
                    )
                hasher.update(chunk)
                target.write(chunk)
        if size == 0:
            raise AppError("Uploaded file is empty")
        _validate_content(extension, destination, head)
    except Exception:
        destination.unlink(missing_ok=True)
        raise

    return StoredFile(
        storage_key=storage_key,
        size_bytes=size,
        checksum=hasher.hexdigest(),
        extension=extension,
        mime_type=SUPPORTED_EXTENSIONS[extension],
    )


GENERATED_EXTENSIONS: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".pdf": "application/pdf",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}


def save_generated(
    *,
    organization_id: uuid.UUID,
    deliverable_id: uuid.UUID,
    version_number: int,
    extension: str,
    content: bytes,
) -> StoredFile:
    if extension not in GENERATED_EXTENSIONS:
        raise AppError(f"Unsupported generated file type '{extension}'")
    if not content:
        raise AppError("Generated file is empty")
    storage_key = (
        f"organizations/{organization_id}/deliverables/{deliverable_id}"
        f"/v{version_number}{extension}"
    )
    destination = _root() / storage_key
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)
    return StoredFile(
        storage_key=storage_key,
        size_bytes=len(content),
        checksum=hashlib.sha256(content).hexdigest(),
        extension=extension,
        mime_type=GENERATED_EXTENSIONS[extension],
    )
