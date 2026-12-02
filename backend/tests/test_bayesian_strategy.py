"""Tests for the Kalman-filter Bayesian tyre degradation strategy endpoint."""

from __future__ import annotations


def test_strategy_uses_kalman_bayesian_model(client):
    resp = client.post(
        "/api/ai/strategy",
        json={
            "driver_code": "ANT",
            "current_lap": 15,
            "current_compound": "SOFT",
            "total_laps": 57,
            "gap_to_leader": 0.0,
            "gap_to_behind": 1.4,
            "gap_ahead": 1.2,
            "track_condition": "DRY",
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["model_type"] == "kalman_bayesian_state_space"
    assert "bayesian_state" in data
    assert data["bayesian_state"]["posterior_variance"] > 0
    assert data["optimal_pit_window"]["start"] <= data["optimal_pit_window"]["end"]
    assert data["suggested_compound"] in {"MEDIUM", "HARD", "SOFT"}


def test_strategy_validation_rejects_invalid_inputs(client):
    # Invalid compound
    assert (
        client.post(
            "/api/ai/strategy",
            json={
                "driver_code": "ANT",
                "current_lap": 10,
                "current_compound": "HYPERSOFT",
                "total_laps": 57,
            },
        ).status_code
        == 422
    )
    # current_lap > total_laps
    assert (
        client.post(
            "/api/ai/strategy",
            json={
                "driver_code": "ANT",
                "current_lap": 65,
                "current_compound": "MEDIUM",
                "total_laps": 57,
            },
        ).status_code
        == 422
    )
