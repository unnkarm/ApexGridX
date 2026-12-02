"""Production-safe WebSocket race rooms with auth, persistence, moderation, limits, and Redis pub/sub."""

from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from pydantic import ValidationError
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from auth import authenticate_websocket, get_current_user
from config import get_settings
from database import SessionLocal, get_db
from models import RoomMessageRecord, User
from rate_limit import rate_limiter
from schemas import RoomMessageIn, validate_room_id
from services.errors import UpstreamServiceError
from services.f1_context import get_f1_overview

logger = logging.getLogger("apexgrid.rooms")

router = APIRouter(tags=["rooms"])

_ALLOWED_STATIC_ROOMS = {"paddock", "strategy-lab", "telemetry-desk"}
_DYNAMIC_RACE_ROOM_RE = re.compile(r"^race-([1-9]|[12]\d|30)(-review)?$")
_BLOCKED_WORDS = {"spam-link", "phishing", "scam-giveaway"}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _is_valid_room(room_id: str) -> bool:
    if room_id in _ALLOWED_STATIC_ROOMS:
        return True
    return bool(_DYNAMIC_RACE_ROOM_RE.match(room_id))


def _moderate_text(text: str) -> tuple[bool, str]:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text).strip()
    if not cleaned:
        return False, "Message cannot be empty"
    if len(cleaned) > 500:
        return False, "Message exceeds 500-character limit"
    lowered = cleaned.lower()
    if any(term in lowered for term in _BLOCKED_WORDS):
        return False, "Message blocked by room moderation policy"
    return True, cleaned


class _RoomBroker:
    """Manages local WebSocket connections and optional Redis Pub/Sub fan-out."""

    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = {}
        self.user_connections: dict[int, int] = {}
        self._redis = None
        self._redis_checked = False
        self._pubsub_tasks: dict[str, asyncio.Task] = {}

    async def _get_redis(self):
        if self._redis_checked:
            return self._redis
        self._redis_checked = True
        settings = get_settings()
        if not settings.redis_url:
            return None
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(settings.redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
            logger.info("WebSocket room broker connected to Redis Pub/Sub")
        except Exception as exc:
            logger.warning("Redis Pub/Sub unavailable (%s); using single-instance broadcast", exc)
            self._redis = None
        return self._redis

    def online_count(self, room_id: str) -> int:
        return len(self.connections.get(room_id, set()))

    async def _ensure_subscriber(self, room_id: str) -> None:
        r = await self._get_redis()
        if r is None or room_id in self._pubsub_tasks:
            return

        async def _reader():
            pubsub = r.pubsub()
            channel = f"apexgrid:room:{room_id}"
            await pubsub.subscribe(channel)
            try:
                async for message in pubsub.listen():
                    if message.get("type") != "message":
                        continue
                    try:
                        payload = json.loads(message["data"])
                    except Exception:
                        continue
                    await self._local_broadcast(room_id, payload)
            except asyncio.CancelledError:
                pass
            finally:
                try:
                    await pubsub.unsubscribe(channel)
                    await pubsub.close()
                except Exception:
                    pass

        self._pubsub_tasks[room_id] = asyncio.create_task(_reader())

    async def join(self, room_id: str, user_id: int, ws: WebSocket) -> Optional[str]:
        settings = get_settings()
        room_set = self.connections.setdefault(room_id, set())
        if len(room_set) >= settings.ws_max_connections_per_room:
            return "Room connection limit reached"
        active_for_user = self.user_connections.get(user_id, 0)
        if active_for_user >= settings.ws_max_connections_per_user:
            return "Too many concurrent WebSocket connections for this account"
        room_set.add(ws)
        self.user_connections[user_id] = active_for_user + 1
        await self._ensure_subscriber(room_id)
        return None

    def leave(self, room_id: str, user_id: int, ws: WebSocket) -> None:
        if room_id in self.connections:
            self.connections[room_id].discard(ws)
        if user_id in self.user_connections:
            new_cnt = max(0, self.user_connections[user_id] - 1)
            if new_cnt == 0:
                self.user_connections.pop(user_id, None)
            else:
                self.user_connections[user_id] = new_cnt

    async def _local_broadcast(self, room_id: str, payload: dict[str, Any]) -> None:
        for ws in list(self.connections.get(room_id, set())):
            try:
                await ws.send_json(payload)
            except Exception:
                self.connections.get(room_id, set()).discard(ws)

    async def publish(self, room_id: str, payload: dict[str, Any]) -> None:
        r = await self._get_redis()
        if r is not None:
            try:
                await r.publish(f"apexgrid:room:{room_id}", json.dumps(payload))
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); falling back to local broadcast", exc)
        await self._local_broadcast(room_id, payload)


broker = _RoomBroker()


def _load_room_history(db: Session, room_id: str, limit: int = 50) -> list[dict[str, Any]]:
    rows = list(
        db.scalars(
            select(RoomMessageRecord)
            .where(RoomMessageRecord.room_id == room_id, RoomMessageRecord.is_deleted.is_(False))
            .order_by(desc(RoomMessageRecord.id))
            .limit(limit)
        ).all()
    )
    rows.reverse()
    return [
        {
            "id": r.id,
            "type": r.msg_type,
            "user": r.username,
            "text": r.text,
            "ts": r.created_at.isoformat().replace("+00:00", "Z") if r.created_at else _now_iso(),
        }
        for r in rows
    ]


def _save_room_message(
    db: Session,
    *,
    room_id: str,
    user_id: Optional[int],
    username: str,
    msg_type: str,
    text: str,
) -> dict[str, Any]:
    rec = RoomMessageRecord(
        room_id=room_id,
        user_id=user_id,
        username=username,
        msg_type=msg_type,
        text=text,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return {
        "id": rec.id,
        "type": rec.msg_type,
        "user": rec.username,
        "text": rec.text,
        "ts": rec.created_at.isoformat().replace("+00:00", "Z") if rec.created_at else _now_iso(),
    }


@router.get("/api/rooms")
async def list_rooms():
    try:
        overview = await get_f1_overview(season="current")
    except UpstreamServiceError:
        overview = {}
    next_race = overview.get("nextRace") or {}
    last_race = overview.get("lastRace") or {}

    def mk(room_id: str, name: str, topic: str) -> dict[str, Any]:
        return {
            "id": room_id,
            "name": name,
            "topic": topic,
            "online": broker.online_count(room_id),
        }

    out: list[dict[str, Any]] = [
        mk("paddock", "Paddock", "General F1 discussion"),
        mk("strategy-lab", "Strategy Lab", "Undercuts, tyre deg, and pit windows"),
        mk("telemetry-desk", "Telemetry Desk", "Speed traces, ERS, and sector deltas"),
    ]
    if next_race and str(next_race.get("round", "")).isdigit():
        rnd = int(next_race["round"])
        out.append(
            mk(
                f"race-{rnd}",
                next_race.get("raceName", f"Round {rnd}"),
                "Weekend predictions & strategy talk",
            )
        )
    if last_race and str(last_race.get("round", "")).isdigit():
        rnd = int(last_race["round"])
        out.append(
            mk(
                f"race-{rnd}-review",
                f"{last_race.get('raceName', f'Round {rnd}')} Review",
                "Post-race analysis & takeaways",
            )
        )
    return {"rooms": out}


@router.get("/api/rooms/{room_id}/history")
def room_history(
    room_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    clean_room = validate_room_id(room_id)
    if not _is_valid_room(clean_room):
        raise HTTPException(status_code=404, detail="Room not found")
    return {"roomId": clean_room, "messages": _load_room_history(db, clean_room, limit=limit)}


@router.delete("/api/rooms/{room_id}/messages/{message_id}")
async def delete_room_message(
    room_id: str,
    message_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    clean_room = validate_room_id(room_id)
    rec = db.get(RoomMessageRecord, message_id)
    if rec is None or rec.room_id != clean_room:
        raise HTTPException(status_code=404, detail="Message not found")
    if rec.user_id != user.id and user.role not in {"moderator", "admin"}:
        raise HTTPException(status_code=403, detail="Not authorized to delete this message")
    rec.is_deleted = True
    db.commit()
    await broker.publish(clean_room, {"type": "delete", "id": message_id})
    return {"deleted": True, "id": message_id}


@router.websocket("/ws/rooms/{room_id}")
async def ws_room(room_id: str, websocket: WebSocket):
    try:
        clean_room = validate_room_id(room_id)
    except HTTPException:
        await websocket.close(code=4404, reason="Invalid room ID")
        return

    if not _is_valid_room(clean_room):
        await websocket.close(code=4404, reason="Room not found")
        return

    with SessionLocal() as db:
        user = authenticate_websocket(websocket, db)
        if user is None:
            await websocket.close(code=4401, reason="Authentication required")
            return
        user_id = user.id
        username = user.username
        history = _load_room_history(db, clean_room, limit=50)

    await websocket.accept()

    limit_err = await broker.join(clean_room, user_id, websocket)
    if limit_err:
        await websocket.send_json({"type": "error", "detail": limit_err})
        await websocket.close(code=4429, reason=limit_err)
        return

    settings = get_settings()
    await websocket.send_json(
        {
            "type": "init",
            "roomId": clean_room,
            "user": username,
            "online": broker.online_count(clean_room),
            "history": history,
        }
    )

    try:
        while True:
            raw = await websocket.receive_json()
            try:
                msg = RoomMessageIn(**raw)
            except ValidationError:
                await websocket.send_json({"type": "error", "detail": "Invalid message payload (max 500 chars)"})
                continue

            allowed, _ = rate_limiter.check(
                key=f"ws:msg:{user_id}:{clean_room}",
                limit=settings.ws_msg_rate_limit_per_10s,
                window_seconds=10,
            )
            if not allowed:
                await websocket.send_json({"type": "error", "detail": "Rate limit exceeded. Slow down."})
                continue

            ok, cleaned_or_reason = _moderate_text(msg.text)
            if not ok:
                await websocket.send_json({"type": "error", "detail": cleaned_or_reason})
                continue

            with SessionLocal() as db:
                payload = _save_room_message(
                    db,
                    room_id=clean_room,
                    user_id=user_id,
                    username=username,
                    msg_type="message",
                    text=cleaned_or_reason,
                )
            await broker.publish(clean_room, payload)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket error in room %s: %s", clean_room, exc)
    finally:
        broker.leave(clean_room, user_id, websocket)
