"""Database-backed community posts, reactions, teams, and prediction league routes."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session, joinedload

from auth import get_current_user, get_optional_user
from database import get_db
from models import (
    Comment,
    Post,
    PostReaction,
    PostUpvote,
    Prediction,
    PredictionContest,
    PredictionLeaderboard,
    Team,
    TeamMembership,
    User,
)
from rate_limit import rate_limiter
from schemas import (
    CreateCommentRequest,
    CreatePostRequest,
    CreatePredictionRequest,
    ReactPostRequest,
)

router = APIRouter(prefix="/api/community", tags=["community"])


def _serialize_post(
    post: Post,
    *,
    comment_count: int,
    reaction_counts: dict[str, int],
    user_upvoted: bool = False,
    user_reaction: Optional[str] = None,
) -> dict:
    return {
        "id": post.id,
        "user_id": post.user_id,
        "user": post.author.username if post.author else "Unknown",
        "author_avatar": (post.author.avatar_url or "helmet-red") if post.author else "helmet-red",
        "author_rank": post.author.rank if post.author else "Rookie",
        "title": post.title,
        "body": post.body or "",
        "tag": post.tag or "General",
        "team": post.team_tag or "",
        "race_tag": post.race_tag or "",
        "upvotes": post.upvotes,
        "hot": post.is_hot or post.upvotes >= 25,
        "comments": comment_count,
        "reactions": reaction_counts,
        "user_upvoted": user_upvoted,
        "user_reaction": user_reaction,
        "created_at": post.created_at.isoformat() if post.created_at else None,
    }


@router.get("/posts")
def list_posts(
    tag: Optional[str] = Query(default=None, max_length=50),
    team: Optional[str] = Query(default=None, max_length=50),
    sort: str = Query(default="hot", pattern="^(hot|recent|top)$"),
    limit: int = Query(default=25, ge=1, le=50),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Post).options(joinedload(Post.author))
    if tag:
        stmt = stmt.where(Post.tag == tag.strip())
    if team:
        stmt = stmt.where(Post.team_tag == team.strip())

    if sort == "recent":
        stmt = stmt.order_by(desc(Post.created_at))
    elif sort == "top":
        stmt = stmt.order_by(desc(Post.upvotes), desc(Post.created_at))
    else:
        stmt = stmt.order_by(desc(Post.is_hot), desc(Post.upvotes), desc(Post.created_at))

    posts = list(db.scalars(stmt.limit(limit)).all())
    if not posts:
        return {"posts": []}

    post_ids = [p.id for p in posts]

    comment_counts = dict(
        db.execute(
            select(Comment.post_id, func.count(Comment.id))
            .where(Comment.post_id.in_(post_ids))
            .group_by(Comment.post_id)
        ).all()
    )

    reaction_rows = db.execute(
        select(PostReaction.post_id, PostReaction.type, func.count(PostReaction.id))
        .where(PostReaction.post_id.in_(post_ids))
        .group_by(PostReaction.post_id, PostReaction.type)
    ).all()
    reactions_map: dict[int, dict[str, int]] = {}
    for pid, rtype, cnt in reaction_rows:
        reactions_map.setdefault(pid, {})[rtype] = int(cnt)

    user_upvoted_ids: set[int] = set()
    user_reaction_map: dict[int, str] = {}
    if user is not None:
        user_upvoted_ids = set(
            db.scalars(
                select(PostUpvote.post_id).where(
                    PostUpvote.user_id == user.id,
                    PostUpvote.post_id.in_(post_ids),
                )
            ).all()
        )
        for pid, rtype in db.execute(
            select(PostReaction.post_id, PostReaction.type).where(
                PostReaction.user_id == user.id,
                PostReaction.post_id.in_(post_ids),
            )
        ).all():
            user_reaction_map[pid] = rtype

    return {
        "posts": [
            _serialize_post(
                p,
                comment_count=int(comment_counts.get(p.id, 0)),
                reaction_counts=reactions_map.get(p.id, {}),
                user_upvoted=p.id in user_upvoted_ids,
                user_reaction=user_reaction_map.get(p.id),
            )
            for p in posts
        ]
    }


@router.post("/posts", status_code=status.HTTP_201_CREATED)
def create_post(
    req: CreatePostRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.enforce(
        key=f"community:post:{user.id}",
        limit=10,
        window_seconds=300,
        detail="Posting rate limit reached. Please wait a few minutes.",
    )
    post = Post(
        user_id=user.id,
        title=req.title.strip(),
        body=(req.body or "").strip() or None,
        tag=req.tag.strip(),
        team_tag=req.team_tag.strip() if req.team_tag else None,
        race_tag=req.race_tag.strip() if req.race_tag else None,
        upvotes=1,
    )
    db.add(post)
    db.flush()
    db.add(PostUpvote(post_id=post.id, user_id=user.id))
    user.reputation += 5
    db.commit()
    db.refresh(post)
    post.author = user
    return {
        "post": _serialize_post(
            post,
            comment_count=0,
            reaction_counts={},
            user_upvoted=True,
        )
    }


@router.post("/posts/{post_id}/upvote")
def toggle_upvote(
    post_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    existing = db.scalar(
        select(PostUpvote).where(PostUpvote.post_id == post_id, PostUpvote.user_id == user.id)
    )
    if existing is not None:
        db.delete(existing)
        post.upvotes = max(0, post.upvotes - 1)
        upvoted = False
    else:
        db.add(PostUpvote(post_id=post_id, user_id=user.id))
        post.upvotes += 1
        upvoted = True

    post.is_hot = post.upvotes >= 25
    db.commit()
    return {"post_id": post_id, "upvotes": post.upvotes, "user_upvoted": upvoted}


@router.post("/posts/{post_id}/react")
def react_to_post(
    post_id: int,
    req: ReactPostRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")

    existing = db.scalar(
        select(PostReaction).where(PostReaction.post_id == post_id, PostReaction.user_id == user.id)
    )
    if existing is not None:
        if existing.type == req.type.value:
            db.delete(existing)
            active_type = None
        else:
            existing.type = req.type.value
            active_type = req.type.value
    else:
        db.add(PostReaction(post_id=post_id, user_id=user.id, type=req.type.value))
        active_type = req.type.value
    db.commit()

    rows = db.execute(
        select(PostReaction.type, func.count(PostReaction.id))
        .where(PostReaction.post_id == post_id)
        .group_by(PostReaction.type)
    ).all()
    return {
        "post_id": post_id,
        "user_reaction": active_type,
        "reactions": {rtype: int(cnt) for rtype, cnt in rows},
    }


@router.delete("/posts/{post_id}", status_code=status.HTTP_200_OK)
def delete_post(
    post_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    if post.user_id != user.id and user.role not in {"moderator", "admin"}:
        raise HTTPException(status_code=403, detail="Not authorized to delete this post")
    db.delete(post)
    db.commit()
    return {"deleted": True, "post_id": post_id}


@router.get("/posts/{post_id}/comments")
def list_comments(post_id: int, db: Session = Depends(get_db)):
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    comments = list(
        db.scalars(
            select(Comment)
            .options(joinedload(Comment.author))
            .where(Comment.post_id == post_id)
            .order_by(Comment.created_at.asc())
        ).all()
    )
    return {
        "comments": [
            {
                "id": c.id,
                "post_id": c.post_id,
                "user": c.author.username if c.author else "Unknown",
                "avatar_url": (c.author.avatar_url or "helmet-red") if c.author else "helmet-red",
                "body": c.body,
                "parent_id": c.parent_id,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in comments
        ]
    }


@router.post("/posts/{post_id}/comments", status_code=status.HTTP_201_CREATED)
def create_comment(
    post_id: int,
    req: CreateCommentRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limiter.enforce(
        key=f"community:comment:{user.id}",
        limit=20,
        window_seconds=60,
        detail="Too many comments in a short window.",
    )
    post = db.get(Post, post_id)
    if post is None:
        raise HTTPException(status_code=404, detail="Post not found")
    c = Comment(
        post_id=post_id,
        user_id=user.id,
        body=req.body.strip(),
        parent_id=req.parent_id,
    )
    db.add(c)
    user.reputation += 2
    db.commit()
    db.refresh(c)
    return {
        "comment": {
            "id": c.id,
            "post_id": c.post_id,
            "user": user.username,
            "avatar_url": user.avatar_url or "helmet-red",
            "body": c.body,
            "parent_id": c.parent_id,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
    }


@router.get("/teams")
def list_teams(
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    teams = list(db.scalars(select(Team).order_by(Team.id.asc())).all())
    member_counts = dict(
        db.execute(
            select(TeamMembership.team_id, func.count(TeamMembership.id))
            .group_by(TeamMembership.team_id)
        ).all()
    )
    joined_ids: set[int] = set()
    if user is not None:
        joined_ids = set(
            db.scalars(
                select(TeamMembership.team_id).where(TeamMembership.user_id == user.id)
            ).all()
        )
    return {
        "teams": [
            {
                "id": t.id,
                "slug": t.slug,
                "name": t.name,
                "color": t.color,
                "emoji": t.emoji,
                "description": t.description,
                "members": int(member_counts.get(t.id, 0)),
                "joined": t.id in joined_ids,
            }
            for t in teams
        ]
    }


@router.post("/teams/{slug}/join")
def toggle_team_membership(
    slug: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    team = db.scalar(select(Team).where(Team.slug == slug.strip().lower()))
    if team is None:
        raise HTTPException(status_code=404, detail="Team community not found")

    existing = db.scalar(
        select(TeamMembership).where(
            TeamMembership.team_id == team.id,
            TeamMembership.user_id == user.id,
        )
    )
    if existing is not None:
        db.delete(existing)
        joined = False
    else:
        db.add(TeamMembership(team_id=team.id, user_id=user.id))
        joined = True
    db.commit()

    count = db.scalar(
        select(func.count(TeamMembership.id)).where(TeamMembership.team_id == team.id)
    )
    return {"slug": team.slug, "joined": joined, "members": int(count or 0)}


@router.get("/predictions")
def get_predictions(
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    contest = db.scalar(
        select(PredictionContest)
        .where(PredictionContest.status == "open")
        .order_by(desc(PredictionContest.season), desc(PredictionContest.round))
    )
    if contest is None:
        contest = db.scalar(
            select(PredictionContest).order_by(desc(PredictionContest.id))
        )

    my_prediction = None
    if contest is not None and user is not None:
        pred = db.scalar(
            select(Prediction).where(
                Prediction.contest_id == contest.id,
                Prediction.user_id == user.id,
            )
        )
        if pred is not None:
            my_prediction = {
                "pole_position": pred.pole_position,
                "race_winner": pred.race_winner,
                "fastest_lap": pred.fastest_lap,
                "p2": pred.p2,
                "p3": pred.p3,
                "points_earned": pred.points_earned,
                "is_scored": pred.is_scored,
            }

    lb_rows = db.execute(
        select(PredictionLeaderboard, User.username, User.rank, User.avatar_url)
        .join(User, User.id == PredictionLeaderboard.user_id)
        .order_by(desc(PredictionLeaderboard.total_pts), desc(PredictionLeaderboard.correct))
        .limit(15)
    ).all()

    leaderboard = [
        {
            "rank": idx,
            "user": username,
            "avatar_url": avatar_url or "helmet-red",
            "user_rank": rank_name,
            "pts": row.total_pts,
            "correct": row.correct,
            "isMe": bool(user is not None and row.user_id == user.id),
        }
        for idx, (row, username, rank_name, avatar_url) in enumerate(lb_rows, start=1)
    ]

    return {
        "contest": (
            {
                "id": contest.id,
                "race_name": contest.race_name,
                "season": contest.season,
                "round": contest.round,
                "closes_at": contest.closes_at.isoformat() if contest.closes_at else None,
                "status": contest.status,
            }
            if contest
            else None
        ),
        "my_prediction": my_prediction,
        "leaderboard": leaderboard,
    }


@router.post("/predictions", status_code=status.HTTP_201_CREATED)
def submit_prediction(
    req: CreatePredictionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.contest_id is not None:
        contest = db.get(PredictionContest, req.contest_id)
    else:
        contest = db.scalar(
            select(PredictionContest)
            .where(PredictionContest.status == "open")
            .order_by(desc(PredictionContest.season), desc(PredictionContest.round))
        )

    if contest is None:
        raise HTTPException(status_code=404, detail="No active prediction contest")

    closes_at = contest.closes_at
    if closes_at.tzinfo is None:
        closes_at = closes_at.replace(tzinfo=timezone.utc)
    if contest.status != "open" or closes_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Prediction contest is closed")

    existing = db.scalar(
        select(Prediction).where(
            Prediction.contest_id == contest.id,
            Prediction.user_id == user.id,
        )
    )
    if existing is None:
        existing = Prediction(
            contest_id=contest.id,
            user_id=user.id,
            pole_position=req.pole_position,
            race_winner=req.race_winner,
            fastest_lap=req.fastest_lap,
            p2=req.p2,
            p3=req.p3,
        )
        db.add(existing)
    else:
        existing.pole_position = req.pole_position
        existing.race_winner = req.race_winner
        existing.fastest_lap = req.fastest_lap
        existing.p2 = req.p2
        existing.p3 = req.p3

    db.commit()
    return {
        "saved": True,
        "contest_id": contest.id,
        "prediction": {
            "pole_position": existing.pole_position,
            "race_winner": existing.race_winner,
            "fastest_lap": existing.fastest_lap,
            "p2": existing.p2,
            "p3": existing.p3,
        },
    }
