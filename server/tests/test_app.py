from fastapi.testclient import TestClient

from engine import RULES_VERSION
from server.app import app


def test_health():
    r = TestClient(app).get("/api/health")
    assert r.status_code == 200
    assert r.json()["rules"] == RULES_VERSION
