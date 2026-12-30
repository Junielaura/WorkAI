from celery import Celery

from app.core.config import settings

celery_app = Celery(
    "smartwork",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.modules.documents.tasks",
        "app.modules.reports.tasks",
        "app.modules.workflows.tasks",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_queue="default",
    task_time_limit=settings.CELERY_TASK_TIME_LIMIT_SECONDS,
    task_soft_time_limit=max(1, settings.CELERY_TASK_TIME_LIMIT_SECONDS - 30),
    beat_schedule={
        "run-due-reports": {
            "task": "smartwork.reports.run_due",
            "schedule": 3600.0,
        },
        "run-scheduled-workflows": {
            "task": "smartwork.workflows.run_scheduled",
            "schedule": 3600.0,
        },
    },
)


@celery_app.task(name="smartwork.ping")
def ping() -> str:
    return "pong"
