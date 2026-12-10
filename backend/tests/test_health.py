from app.db import get_db
from app.main import APP_VERSION, app


def test_health_reports_api_and_database(anon_client):
    r = anon_client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "database": "ok", "version": APP_VERSION}


def test_health_returns_503_when_database_is_down(anon_client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError("connexion refusée")

    app.dependency_overrides[get_db] = lambda: BrokenSession()
    r = anon_client.get("/health")
    assert r.status_code == 503
    assert r.json()["database"] == "unavailable"
