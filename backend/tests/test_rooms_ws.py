"""Tests for production-safe WebSocket rooms (auth, validation, persistence, moderation)."""

from __future__ import annotations

import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import register_and_get_headers


def test_room_validation_and_unauthenticated_ws_rejection(client):
    assert client.get("/api/rooms/bad!room/history").status_code == 422
    assert client.get("/api/rooms/nonexistent_custom_room/history").status_code == 404

    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws/rooms/paddock"):
            pass
    assert exc.value.code == 4401

    headers = register_and_get_headers(client, username="ws_user", email="ws@test.dev")
    token = headers["Authorization"].split(" ", 1)[1]
    with pytest.raises(WebSocketDisconnect) as exc2:
        with client.websocket_connect(f"/ws/rooms/unauthorized-room?token={token}"):
            pass
    assert exc2.value.code == 4404


def test_authenticated_ws_room_persistence_and_moderation(client):
    headers = register_and_get_headers(client, username="paddock_fan", email="fan@test.dev")
    token = headers["Authorization"].split(" ", 1)[1]

    with client.websocket_connect(f"/ws/rooms/paddock?token={token}") as ws:
        init_msg = ws.receive_json()
        assert init_msg["type"] == "init"
        assert init_msg["user"] == "paddock_fan"

        # Blocked term rejected by moderation
        ws.send_json({"type": "message", "text": "Check this scam-giveaway now!"})
        err_msg = ws.receive_json()
        assert err_msg["type"] == "error"

        # Valid message persisted and broadcast
        ws.send_json({"type": "message", "text": "Box this lap for Hards!"})
        chat_msg = ws.receive_json()
        assert chat_msg["type"] == "message"
        assert chat_msg["user"] == "paddock_fan"
        assert chat_msg["text"] == "Box this lap for Hards!"
        msg_id = chat_msg["id"]

    # History persists across reconnects and HTTP endpoint
    hist = client.get("/api/rooms/paddock/history")
    assert hist.status_code == 200
    assert any(m["text"] == "Box this lap for Hards!" for m in hist.json()["messages"])

    # Author can delete own message; other user cannot
    other_headers = register_and_get_headers(client, username="other_fan", email="otherfan@test.dev")
    assert client.delete(f"/api/rooms/paddock/messages/{msg_id}", headers=other_headers).status_code == 403
    assert client.delete(f"/api/rooms/paddock/messages/{msg_id}", headers=headers).status_code == 200
