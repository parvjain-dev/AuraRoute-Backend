from fastapi.testclient import TestClient

from auraroute.main import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_list_restaurants_endpoint() -> None:
    response = client.get("/api/v1/restaurants")
    assert response.status_code == 200
    assert isinstance(response.json(), list)