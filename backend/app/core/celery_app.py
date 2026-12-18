"""Celery background processing configuration for Diaspora Project Hub."""

from __future__ import annotations

from celery import Celery

from app.core.config import get_settings

settings = get_settings()

celery_app = Celery(
    "dph_worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_always_eager=settings.CELERY_TASK_ALWAYS_EAGER,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)


@celery_app.task(name="system.ping")
def ping_worker() -> dict[str, str]:
    """Baseline health verification task for Celery background worker."""
    return {"status": "ok", "worker": "dph_worker"}
