from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def get_health() -> dict[str, str]:
    """Health check endpoint to verify service availability."""
    return {
        "status": "healthy",
        "service": "clinical-rag-platform",
    }
