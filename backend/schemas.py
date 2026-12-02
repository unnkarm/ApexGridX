"""Strict request/parameter validation schemas for ApexGrid."""

from __future__ import annotations

import re
from enum import Enum
from typing import Literal, Optional

from fastapi import HTTPException, status
from pydantic import BaseModel, Field, field_validator

SEASON_RE = re.compile(r"^(current|(19[5-9]\d|20[0-3]\d))$")
DRIVER_ID_RE = re.compile(r"^[a-z0-9_]{2,40}$")
DRIVER_CODE_RE = re.compile(r"^[A-Z0-9]{2,4}$")
USERNAME_RE = re.compile(r"^[a-zA-Z0-9_]{3,30}$")
ROOM_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class CompoundEnum(str, Enum):
    SOFT = "SOFT"
    MEDIUM = "MEDIUM"
    HARD = "HARD"
    INTERMEDIATE = "INTERMEDIATE"
    WET = "WET"


class TrackConditionEnum(str, Enum):
    DRY = "DRY"
    DAMP = "DAMP"
    WET = "WET"


class ReactionTypeEnum(str, Enum):
    OVERTAKE = "overtake"
    HOT_TAKE = "hot_take"
    STRATEGY = "strategy"
    DISASTER = "disaster"


def validate_season(season: str) -> str:
    s = (season or "").strip().lower()
    if not SEASON_RE.match(s):
        raise HTTPException(
            status_code=422,
            detail="season must be 'current' or a valid year between 1950 and 2039",
        )
    return s


def validate_round(round_num: int) -> int:
    if not (1 <= round_num <= 30):
        raise HTTPException(
            status_code=422,
            detail="round must be between 1 and 30",
        )
    return round_num


def validate_limit(limit: int, *, maximum: int = 100) -> int:
    if not (1 <= limit <= maximum):
        raise HTTPException(
            status_code=422,
            detail=f"limit must be between 1 and {maximum}",
        )
    return limit


def validate_driver_id(driver_id: str) -> str:
    d = (driver_id or "").strip().lower()
    if not DRIVER_ID_RE.match(d):
        raise HTTPException(
            status_code=422,
            detail="driver_id must contain 2-40 lowercase letters, digits, or underscores",
        )
    return d


def validate_room_id(room_id: str) -> str:
    r = (room_id or "").strip().lower()
    if not ROOM_ID_RE.match(r):
        raise HTTPException(
            status_code=422,
            detail="room_id must be 2-48 lowercase alphanumeric characters, hyphens, or underscores",
        )
    return r


def validate_username_value(username: str) -> str:
    u = (username or "").strip()
    if not USERNAME_RE.match(u):
        raise ValueError("username must be 3-30 characters (letters, digits, underscores)")
    return u


# ── Auth Schemas ──────────────────────────────────────────────────────────


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=72)
    avatar_url: Optional[str] = Field(default="helmet-red", max_length=120)
    favorite_driver: Optional[str] = Field(default=None, max_length=10)
    favorite_team: Optional[str] = Field(default=None, max_length=50)

    @field_validator("username")
    @classmethod
    def _v_username(cls, v: str) -> str:
        return validate_username_value(v)

    @field_validator("email")
    @classmethod
    def _v_email(cls, v: str) -> str:
        e = v.strip().lower()
        if not EMAIL_RE.match(e):
            raise ValueError("Invalid email address")
        return e

    @field_validator("avatar_url")
    @classmethod
    def _v_avatar(cls, v: Optional[str]) -> str:
        val = (v or "helmet-red").strip()
        if not re.match(r"^[a-z0-9_-]{2,40}$", val):
            return "helmet-red"
        return val


class LoginRequest(BaseModel):
    username_or_email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=72)


class UserProfileUpdate(BaseModel):
    avatar_url: Optional[str] = Field(default=None, max_length=120)
    favorite_driver: Optional[str] = Field(default=None, max_length=10)
    favorite_team: Optional[str] = Field(default=None, max_length=50)


# ── AI Schemas ────────────────────────────────────────────────────────────


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=1000)

    @field_validator("content")
    @classmethod
    def _strip_content(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Message content cannot be blank")
        return cleaned


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(..., min_length=1, max_length=20)
    race_context: Optional[str] = Field(default=None, max_length=500)


class StrategyRequest(BaseModel):
    driver_code: str = Field(..., min_length=2, max_length=4)
    current_lap: int = Field(..., ge=1, le=100)
    current_compound: CompoundEnum
    total_laps: int = Field(..., ge=5, le=100)
    gap_to_leader: float = Field(default=0.0, ge=0.0, le=600.0)
    gap_to_behind: float = Field(default=2.0, ge=0.0, le=600.0)
    gap_ahead: Optional[float] = Field(default=None, ge=0.0, le=600.0)
    track_condition: TrackConditionEnum = TrackConditionEnum.DRY
    observed_lap_times: Optional[list[float]] = Field(default=None, max_length=100)
    base_pace_s: Optional[float] = Field(default=None, ge=50.0, le=200.0)

    @field_validator("driver_code")
    @classmethod
    def _v_driver_code(cls, v: str) -> str:
        c = v.strip().upper()
        if not DRIVER_CODE_RE.match(c):
            raise ValueError("driver_code must be 2-4 uppercase alphanumeric characters")
        return c

    @field_validator("current_lap")
    @classmethod
    def _v_lap_bounds(cls, v: int, info) -> int:
        return v

    def model_post_init(self, __context) -> None:
        if self.current_lap > self.total_laps:
            raise ValueError("current_lap cannot exceed total_laps")


# ── Community Schemas ─────────────────────────────────────────────────────


class CreatePostRequest(BaseModel):
    title: str = Field(..., min_length=4, max_length=180)
    body: Optional[str] = Field(default=None, max_length=4000)
    tag: str = Field(default="Strategy Debate", min_length=2, max_length=50)
    team_tag: Optional[str] = Field(default=None, max_length=50)
    race_tag: Optional[str] = Field(default=None, max_length=100)


class ReactPostRequest(BaseModel):
    type: ReactionTypeEnum


class CreateCommentRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=1500)
    parent_id: Optional[int] = Field(default=None, ge=1)


class CreatePredictionRequest(BaseModel):
    contest_id: Optional[int] = Field(default=None, ge=1)
    pole_position: str = Field(..., min_length=2, max_length=4)
    race_winner: str = Field(..., min_length=2, max_length=4)
    fastest_lap: str = Field(..., min_length=2, max_length=4)
    p2: str = Field(..., min_length=2, max_length=4)
    p3: str = Field(..., min_length=2, max_length=4)

    @field_validator("pole_position", "race_winner", "fastest_lap", "p2", "p3")
    @classmethod
    def _v_code(cls, v: str) -> str:
        c = v.strip().upper()
        if not DRIVER_CODE_RE.match(c):
            raise ValueError("Driver code must be 2-4 uppercase letters/digits")
        return c


# ── WebSocket Room Schemas ────────────────────────────────────────────────


class RoomMessageIn(BaseModel):
    type: Literal["message"] = "message"
    text: str = Field(..., min_length=1, max_length=500)
