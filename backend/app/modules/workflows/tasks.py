import app.db.models  # noqa: F401  # register all mappers for the worker process
from app.db.session import SessionLocal
from app.modules.workflows import service
from app.workers.celery_app import celery_app


@celery_app.task(name="smartwork.workflows.run_scheduled")
def run_scheduled_workflows() -> int:
    db = SessionLocal()
    try:
        count = service.run_scheduled_workflows(db)
        db.commit()
        return count
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
