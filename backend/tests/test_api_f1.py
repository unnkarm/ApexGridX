"""Tests for F1 data validation, upstream error handling, and labeled fallback."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from services.errors import UpstreamTimeoutError, UpstreamUnavailableError


def test_health_endpoints(client):
    assert client.get("/healthz").status_code == 200
    ready = client.get("/readyz")
    assert ready.status_code == 200
    assert ready.json()["database"] == "ok"


def test_input_validation_constraints(client):
    assert client.get("/api/standings/drivers?season=bad_season").status_code == 422
    assert client.get("/api/standings/drivers?season=1940").status_code == 422
    assert client.get("/api/races/0/results?season=2026").status_code == 422
    assert client.get("/api/races/99/results?season=2026").status_code == 422
    assert client.get("/api/drivers/invalid!id/seasons").status_code == 422
    assert client.get("/api/drivers/verstappen/results?limit=500").status_code == 422


def test_upstream_timeout_returns_504_not_500(client):
    with patch("services.ergast_fetcher.get_driver_standings", new=AsyncMock(side_effect=UpstreamTimeoutError("jolpica", "Timeout"))):
        resp = client.get("/api/standings/drivers?season=2026")
    assert resp.status_code == 504
    body = resp.json()
    assert body["error"] == "upstream_error"
    assert body["service"] == "jolpica"


def test_overview_marks_offline_snapshot_fallback(client):
    with patch("services.ergast_fetcher.get_driver_standings", new=AsyncMock(side_effect=UpstreamUnavailableError("jolpica", "Down"))):
        resp = client.get("/api/f1/overview?season=current")
    assert resp.status_code == 200
    data = resp.json()
    assert data["isFallback"] is True
    assert data["dataSource"] == "offline_snapshot"
    assert len(data["driverStandings"]) > 0


def test_telemetry_session_marks_fallback_when_openf1_down(client):
    with patch("services.openf1_service.get_session_dashboard", new=AsyncMock(side_effect=UpstreamUnavailableError("openf1", "Down"))):
        resp = client.get("/api/f1/telemetry/session")
    assert resp.status_code == 200
    data = resp.json()
    assert data["isFallback"] is True
    assert data["dataSource"] == "demo_fallback"
    assert len(data["strategies"]) > 0
