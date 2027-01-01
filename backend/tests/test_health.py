from sqlalchemy.exc import OperationalError

from app.infrastructure.database import get_session


def test_health(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_database_health_against_postgresql(client):
    response = client.get("/api/v1/health/db")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_unavailable_returns_503_without_detail(app, client):
    class BrokenSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("secret connection detail"))

    app.dependency_overrides[get_session] = lambda: BrokenSession()

    response = client.get("/api/v1/health/db")

    assert response.status_code == 503
    assert response.json()["error"]["message"] == "Database is unavailable"
    assert "secret" not in response.text
