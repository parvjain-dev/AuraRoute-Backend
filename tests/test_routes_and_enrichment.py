from fastapi.testclient import TestClient
import pytest

from auraroute.core.config import get_settings
from auraroute.main import app

client = TestClient(app)


def test_enrichment_fallback_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "gemini_api_key", None)

    response = client.post(
        "/api/v1/enrichment/analyze",
        json={
            "name": "Maddur Highway Tiffin Point",
            "town_name": "Maddur",
            "state_name": "Karnataka",
            "context_notes": "Pure veg breakfast and filter coffee stop along the highway.",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Maddur Highway Tiffin Point"
    assert body["source_mode"] == "heuristic_fallback"
    assert "pure_veg" in body["uniqueness_tags"]
    assert 1.0 <= body["llm_score"] <= 5.0


def test_route_stops_corridor_ordering() -> None:
    response = client.post(
        "/api/v1/routes/stops",
        json={
            "waypoints": [
                {"lat": 12.9716, "lon": 77.5946},
                {"lat": 12.7985, "lon": 77.3846},
                {"lat": 12.5847, "lon": 77.0425},
                {"lat": 12.3118, "lon": 76.6542},
                {"lat": 11.8055, "lon": 76.6927},
            ],
            "max_detour_km": 10.0,
            "tags": ["pure_veg"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total_matches"] >= 3
    progress_values = [stop["route_progress_pct"] for stop in body["stops"]]
    assert progress_values == sorted(progress_values)