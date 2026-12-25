import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database import is_database_available
from app.main import app


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_healthy_when_database_is_up(client):
    app.dependency_overrides[is_database_available] = lambda: True

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "database": "up"}


def test_unhealthy_when_database_is_down(client):
    app.dependency_overrides[is_database_available] = lambda: False

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unhealthy", "database": "down"}
