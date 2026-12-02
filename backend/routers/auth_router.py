"""Authentication and user profile routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from auth import create_access_token, get_current_user, hash_password, verify_password
from database import get_db
from models import PredictionLeaderboard, User
from rate_limit import rate_limiter
from schemas import LoginRequest, RegisterRequest, UserProfileUpdate

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "role": user.role,
        "avatar_url": user.avatar_url or "helmet-red",
        "favorite_driver": user.favorite_driver,
        "favorite_team": user.favorite_team,
        "reputation": user.reputation,
        "rank": user.rank,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(req: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.enforce(
        key=f"auth:reg:{_client_ip(request)}",
        limit=10,
        window_seconds=300,
        detail="Too many registration attempts. Please try again shortly.",
    )
    existing = db.scalar(
        select(User).where(or_(User.username == req.username, User.email == req.email))
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered",
        )

    user = User(
        username=req.username,
        email=req.email,
        password_hash=hash_password(req.password),
        role="user",
        avatar_url=req.avatar_url or "helmet-red",
        favorite_driver=req.favorite_driver.upper() if req.favorite_driver else None,
        favorite_team=req.favorite_team.strip() if req.favorite_team else None,
    )
    db.add(user)
    db.flush()
    db.add(PredictionLeaderboard(user_id=user.id, total_pts=0, correct=0, season=2026))
    db.commit()
    db.refresh(user)

    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.post("/login")
def login(req: LoginRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.enforce(
        key=f"auth:login:{_client_ip(request)}",
        limit=20,
        window_seconds=300,
        detail="Too many login attempts. Please wait a few minutes.",
    )
    ident = req.username_or_email.strip()
    user = db.scalar(
        select(User).where(or_(User.username == ident, User.email == ident.lower()))
    )
    if user is None or not verify_password(req.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    if user.is_banned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is suspended",
        )

    token = create_access_token(user)
    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": _serialize_user(user)}


@router.patch("/me")
def update_me(
    req: UserProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.avatar_url is not None:
        user.avatar_url = req.avatar_url.strip() or "helmet-red"
    if req.favorite_driver is not None:
        user.favorite_driver = req.favorite_driver.strip().upper() or None
    if req.favorite_team is not None:
        user.favorite_team = req.favorite_team.strip() or None
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user)}
