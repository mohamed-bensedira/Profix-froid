from fastapi.testclient import TestClient

from app.main import app


def test_live_health() -> None:
    client = TestClient(app)
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_ready_health_checks_database(client) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json()["database"] == "ok"


def test_production_settings_reject_insecure_defaults() -> None:
    from pydantic import ValidationError

    from app.core.config import Settings

    try:
        Settings(app_env="production", secret_key="REPLACE_WITH_AT_LEAST_32_RANDOM_CHARACTERS", cookie_secure=False, allowed_origins="http://localhost:8080")
    except ValidationError:
        pass
    else:
        raise AssertionError("Production settings must reject placeholder secrets and insecure cookies")
