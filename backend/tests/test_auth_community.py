"""Tests for authentication, authorization, and database-backed community routes."""

from __future__ import annotations

from tests.conftest import register_and_get_headers


def test_register_login_and_me_flow(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "username": "landonorris",
            "email": "lando@mclaren.test",
            "password": "StrongPassword123!",
            "avatar_url": "helmet-papaya",
            "favorite_driver": "NOR",
        },
    )
    assert resp.status_code == 201, resp.text
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["username"] == "landonorris"
    assert me.json()["user"]["avatar_url"] == "helmet-papaya"

    # Update avatar
    upd = client.patch("/api/auth/me", headers=headers, json={"avatar_url": "helmet-gold"})
    assert upd.status_code == 200
    assert upd.json()["user"]["avatar_url"] == "helmet-gold"

    # Duplicate registration blocked
    dup = client.post(
        "/api/auth/register",
        json={"username": "landonorris", "email": "other@test.dev", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"username_or_email": "lando@mclaren.test", "password": "StrongPassword123!"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


def test_community_requires_auth_for_mutations_and_enforces_ownership(client):
    assert client.post("/api/community/posts", json={"title": "Unauthorized post"}).status_code == 401

    user1_headers = register_and_get_headers(client, username="user_one", email="u1@test.dev")
    user2_headers = register_and_get_headers(client, username="user_two", email="u2@test.dev")

    created = client.post(
        "/api/community/posts",
        headers=user1_headers,
        json={"title": "Abu Dhabi 1-stop vs 2-stop analysis", "body": "Hard tyre deg is low.", "tag": "Strategy Debate"},
    )
    assert created.status_code == 201
    post_id = created.json()["post"]["id"]

    # Upvote + reaction
    up = client.post(f"/api/community/posts/{post_id}/upvote", headers=user2_headers)
    assert up.status_code == 200
    assert up.json()["upvotes"] == 2

    react = client.post(f"/api/community/posts/{post_id}/react", headers=user2_headers, json={"type": "strategy"})
    assert react.status_code == 200
    assert react.json()["reactions"]["strategy"] == 1

    # Comment
    cmt = client.post(f"/api/community/posts/{post_id}/comments", headers=user2_headers, json={"body": "Agreed!"})
    assert cmt.status_code == 201

    # Non-owner cannot delete
    forbidden = client.delete(f"/api/community/posts/{post_id}", headers=user2_headers)
    assert forbidden.status_code == 403

    # Owner can delete
    deleted = client.delete(f"/api/community/posts/{post_id}", headers=user1_headers)
    assert deleted.status_code == 200


def test_teams_and_predictions_persistence(client):
    headers = register_and_get_headers(client, username="strategist1", email="strat@test.dev")

    teams = client.get("/api/community/teams", headers=headers).json()["teams"]
    assert len(teams) >= 4
    slug = teams[0]["slug"]

    joined = client.post(f"/api/community/teams/{slug}/join", headers=headers)
    assert joined.status_code == 200
    assert joined.json()["joined"] is True
    assert joined.json()["members"] == 1

    pred = client.post(
        "/api/community/predictions",
        headers=headers,
        json={"pole_position": "ANT", "race_winner": "ANT", "fastest_lap": "NOR", "p2": "VER", "p3": "RUS"},
    )
    assert pred.status_code == 201

    fetched = client.get("/api/community/predictions", headers=headers).json()
    assert fetched["my_prediction"]["race_winner"] == "ANT"
    assert len(fetched["leaderboard"]) >= 1
