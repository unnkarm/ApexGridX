"""SQLAlchemy ORM models for ApexGrid."""

from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user")  # user | moderator | admin
    is_banned = Column(Boolean, nullable=False, default=False)
    avatar_url = Column(Text, nullable=True)
    favorite_driver = Column(String(10), nullable=True)
    favorite_team = Column(String(50), nullable=True)
    reputation = Column(Integer, nullable=False, default=0)
    rank = Column(String(20), nullable=False, default="Rookie")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    posts = relationship("Post", back_populates="author", cascade="all, delete-orphan")


class Team(Base):
    __tablename__ = "teams"

    id = Column(Integer, primary_key=True)
    slug = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    color = Column(String(20), nullable=False, default="#e10600")
    emoji = Column(String(16), nullable=False, default="🏎️")
    description = Column(Text, nullable=False, default="")
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class TeamMembership(Base):
    __tablename__ = "team_memberships"
    __table_args__ = (UniqueConstraint("team_id", "user_id", name="uq_team_user"),)

    id = Column(Integer, primary_key=True)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    joined_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Post(Base):
    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(Text, nullable=False)
    body = Column(Text, nullable=True)
    tag = Column(String(50), nullable=True, index=True)
    team_tag = Column(String(50), nullable=True, index=True)
    race_tag = Column(String(100), nullable=True, index=True)
    upvotes = Column(Integer, nullable=False, default=0)
    is_hot = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    author = relationship("User", back_populates="posts")
    comments = relationship("Comment", back_populates="post", cascade="all, delete-orphan")


class PostUpvote(Base):
    __tablename__ = "post_upvotes"
    __table_args__ = (UniqueConstraint("post_id", "user_id", name="uq_post_upvote_user"),)

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PostReaction(Base):
    __tablename__ = "post_reactions"
    __table_args__ = (UniqueConstraint("post_id", "user_id", name="uq_post_reaction_user"),)

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    type = Column(String(20), nullable=False)  # overtake | hot_take | strategy | disaster


class Comment(Base):
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    body = Column(Text, nullable=False)
    parent_id = Column(Integer, ForeignKey("comments.id", ondelete="SET NULL"), nullable=True)
    upvotes = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)

    post = relationship("Post", back_populates="comments")
    author = relationship("User")


class PredictionContest(Base):
    __tablename__ = "prediction_contests"
    __table_args__ = (UniqueConstraint("season", "round", name="uq_contest_season_round"),)

    id = Column(Integer, primary_key=True)
    race_name = Column(String(100), nullable=False)
    season = Column(Integer, nullable=False)
    round = Column(Integer, nullable=False)
    closes_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(20), nullable=False, default="open")  # open | closed | scored
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (UniqueConstraint("contest_id", "user_id", name="uq_prediction_contest_user"),)

    id = Column(Integer, primary_key=True)
    contest_id = Column(Integer, ForeignKey("prediction_contests.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    pole_position = Column(String(10), nullable=True)
    race_winner = Column(String(10), nullable=True)
    fastest_lap = Column(String(10), nullable=True)
    p2 = Column(String(10), nullable=True)
    p3 = Column(String(10), nullable=True)
    points_earned = Column(Integer, nullable=False, default=0)
    is_scored = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class PredictionLeaderboard(Base):
    __tablename__ = "prediction_leaderboard"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    total_pts = Column(Integer, nullable=False, default=0)
    correct = Column(Integer, nullable=False, default=0)
    season = Column(Integer, nullable=False, default=2026)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)


class RoomMessageRecord(Base):
    __tablename__ = "room_messages"

    id = Column(Integer, primary_key=True)
    room_id = Column(String(64), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    username = Column(String(50), nullable=False)
    msg_type = Column(String(20), nullable=False, default="message")  # message | system
    text = Column(Text, nullable=False)
    is_deleted = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow, index=True)


class ApiCacheEntry(Base):
    __tablename__ = "api_cache"

    cache_key = Column(String(255), primary_key=True)
    payload_json = Column(Text, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False, index=True)
    updated_at = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
