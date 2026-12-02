"""Idempotent database seed helper for fresh deployments."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from auth import hash_password
from models import (
    Post,
    PredictionContest,
    PredictionLeaderboard,
    Team,
    User,
)

DEFAULT_TEAMS = [
    ("mercedes", "Mercedes Pitwall", "#27F4D2", "⭐", "Silver Arrows strategy, telemetry, and championship updates."),
    ("ferrari", "Ferrari Tifosi", "#E8002D", "🔴", "Scuderia Ferrari race weekend threads and technical breakdowns."),
    ("red-bull", "Red Bull Garage", "#3671C6", "🏆", "Oracle Red Bull Racing setup analysis and pace tracking."),
    ("mclaren", "McLaren Papaya Hub", "#FF8000", "🟠", "Papaya strategy debates, upgrades, and driver comparisons."),
    ("williams", "Williams Grove", "#37BEDD", "🔵", "Grove telemetry watch and midfield battle insights."),
    ("aston-martin", "Aston Martin HQ", "#358C75", "💚", "Silverstone factory updates and race strategy discussions."),
]

DEFAULT_POSTS = [
    (
        "RacingNerd_88",
        "Qatar GP stint analysis: why the early Medium-to-Hard switch paid off",
        "Looking at the Lusail stint degradation curves, pitting before lap 10 avoided traffic and kept thermal deg under control.",
        "Strategy Debate",
        "Mercedes",
        "Qatar GP 2026",
        42,
        True,
    ),
    (
        "PapayaNation",
        "McLaren vs Red Bull straight-line efficiency heading into Abu Dhabi",
        "Comparing speed-trap traces from Lusail shows McLaren running slightly more rear wing for sector 2 grip.",
        "Tech Analysis",
        "McLaren",
        "Abu Dhabi GP 2026",
        31,
        True,
    ),
    (
        "TifosiFanatic",
        "Ferrari tyre warm-up profile in cooler evening conditions",
        "Hamilton and Leclerc both showed strong late-stint pace once the Hard compound reached optimal carcass temp.",
        "Driver Analysis",
        "Ferrari",
        "Qatar GP 2026",
        24,
        False,
    ),
]


def seed_initial_data(db: Session) -> None:
    """Populate baseline teams, contest, and sample posts only if DB is empty."""
    if db.scalar(select(Team.id).limit(1)) is None:
        for slug, name, color, emoji, desc in DEFAULT_TEAMS:
            db.add(Team(slug=slug, name=name, color=color, emoji=emoji, description=desc))
        db.flush()

    if db.scalar(select(User.id).limit(1)) is None:
        demo_users = [
            ("RacingNerd_88", "racingnerd@apexgrid.local", "ANT", "Mercedes", 248, "Engineer"),
            ("PapayaNation", "papaya@apexgrid.local", "NOR", "McLaren", 196, "Strategist"),
            ("TifosiFanatic", "tifosi@apexgrid.local", "LEC", "Ferrari", 172, "Strategist"),
        ]
        created_users: dict[str, User] = {}
        pw = hash_password("ApexGridDemo!2026")
        for uname, email, drv, team, rep, rank in demo_users:
            u = User(
                username=uname,
                email=email,
                password_hash=pw,
                role="user",
                favorite_driver=drv,
                favorite_team=team,
                reputation=rep,
                rank=rank,
            )
            db.add(u)
            created_users[uname] = u
        db.flush()

        for uname, pts, correct in [("RacingNerd_88", 248, 10), ("PapayaNation", 196, 8), ("TifosiFanatic", 172, 7)]:
            db.add(PredictionLeaderboard(user_id=created_users[uname].id, total_pts=pts, correct=correct, season=2026))

        for uname, title, body, tag, team_tag, race_tag, upvotes, is_hot in DEFAULT_POSTS:
            db.add(
                Post(
                    user_id=created_users[uname].id,
                    title=title,
                    body=body,
                    tag=tag,
                    team_tag=team_tag,
                    race_tag=race_tag,
                    upvotes=upvotes,
                    is_hot=is_hot,
                )
            )

    if db.scalar(select(PredictionContest.id).limit(1)) is None:
        db.add(
            PredictionContest(
                race_name="Abu Dhabi Grand Prix",
                season=2026,
                round=23,
                closes_at=datetime.now(timezone.utc) + timedelta(days=4),
                status="open",
            )
        )

    db.commit()
