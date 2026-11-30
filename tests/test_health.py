from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root_endpoint() -> None:
    """Test the root endpoint returns 200 and environment development."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "Welcome to clinical-rag-platform"
    assert data["environment"] == "development"


def test_health_endpoint() -> None:
    """Test the health check endpoint returns 200 and status healthy."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "clinical-rag-platform"


@patch("app.api.health.check_postgres", return_value=(True, "connected"))
@patch("app.api.health.check_qdrant", return_value=(True, "connected"))
def test_readiness_healthy(mock_qdrant, mock_postgres) -> None:
    """Test readiness endpoint when all dependent databases are healthy."""
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ready"
    assert data["checks"]["postgres"] == "connected"
    assert data["checks"]["qdrant"] == "connected"


@patch("app.api.health.check_postgres", return_value=(False, "unavailable"))
@patch("app.api.health.check_qdrant", return_value=(True, "connected"))
def test_readiness_postgres_unhealthy(mock_qdrant, mock_postgres) -> None:
    """Test readiness endpoint returns 503 when PostgreSQL is down."""
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "unhealthy"
    assert data["checks"]["postgres"] == "unavailable"
    assert data["checks"]["qdrant"] == "connected"


@patch("app.api.health.check_postgres", return_value=(True, "connected"))
@patch("app.api.health.check_qdrant", return_value=(False, "unavailable"))
def test_readiness_qdrant_unhealthy(mock_qdrant, mock_postgres) -> None:
    """Test readiness endpoint returns 503 when Qdrant is down."""
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    data = response.json()
    assert data["status"] == "unhealthy"
    assert data["checks"]["postgres"] == "connected"
    assert data["checks"]["qdrant"] == "unavailable"
