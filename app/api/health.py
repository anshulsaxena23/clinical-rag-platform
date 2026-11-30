import logging
from typing import Any

import psycopg
from fastapi import APIRouter, Response, status
from qdrant_client import QdrantClient

from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


def check_postgres(database_url: str) -> tuple[bool, str]:
    """Verify PostgreSQL connectivity by executing a lightweight query."""
    try:
        with psycopg.connect(database_url, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.fetchone()
        return True, "connected"
    except Exception as exc:
        logger.error("PostgreSQL health check failed: %s", exc, exc_info=True)
        return False, "unavailable"


def check_qdrant(qdrant_url: str) -> tuple[bool, str]:
    """Verify Qdrant connectivity by requesting cluster collections."""
    try:
        client = QdrantClient(url=qdrant_url, timeout=3)
        client.get_collections()
        return True, "connected"
    except Exception as exc:
        logger.error("Qdrant health check failed: %s", exc, exc_info=True)
        return False, "unavailable"


@router.get("/health")
def get_health() -> dict[str, str]:
    """Health check endpoint to verify service availability."""
    return {
        "status": "healthy",
        "service": settings.app_name,
    }


@router.get("/ready")
def get_readiness(response: Response) -> dict[str, Any]:
    """Readiness probe to verify database and vector store connectivity."""
    pg_ok, pg_msg = check_postgres(settings.database_url)
    qdrant_ok, qdrant_msg = check_qdrant(settings.qdrant_url)

    all_ready = pg_ok and qdrant_ok
    if not all_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if all_ready else "unhealthy",
        "service": settings.app_name,
        "checks": {
            "postgres": pg_msg,
            "qdrant": qdrant_msg,
        },
    }
