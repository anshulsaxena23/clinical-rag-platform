from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import settings

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
)

app.include_router(
    health_router,
    prefix="/api/v1",
    tags=["Health"],
)


@app.get("/")
def get_root() -> dict[str, str]:
    """Root endpoint providing service greeting and current environment."""
    return {
        "message": f"Welcome to {settings.app_name}",
        "environment": settings.app_environment,
    }
