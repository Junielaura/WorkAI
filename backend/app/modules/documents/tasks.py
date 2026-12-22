import uuid

import app.db.models  # noqa: F401  # register all mappers for the worker process
from app.db.session import SessionLocal
from app.modules.documents import service
from app.workers.celery_app import celery_app


@celery_app.task(name="smartwork.documents.process")
def process_document(document_id: str, version_id: str) -> None:
    db = SessionLocal()
    try:
        service.process_version_by_ids(
            db, uuid.UUID(document_id), uuid.UUID(version_id)
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
