import app.db.models  # noqa: F401  # register all mappers for the worker process
from app.db.session import SessionLocal
from app.modules.reports import service
from app.workers.celery_app import celery_app


@celery_app.task(name="smartwork.reports.run_due")
def run_due_reports() -> int:
    db = SessionLocal()
    try:
        count = service.run_due_reports(db)
        db.commit()
        return count
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
