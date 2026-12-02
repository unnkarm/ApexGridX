"""F1 overview & snapshot fallback service (Jolpica F1 primary)."""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Optional

from config import get_settings
from services import ergast_fetcher
from services.errors import UpstreamServiceError

logger = logging.getLogger("apexgrid.context")

# Accurate December 2026 offline snapshot — ONLY used if live upstream fails and ENABLE_SNAPSHOT_FALLBACK=true
SNAPSHOT_2026_OVERVIEW: dict[str, Any] = {
    "season": "2026",
    "round": "22",
    "dataSource": "offline_snapshot",
    "isFallback": True,
    "driverStandings": [
        {"position": "1", "points": "427", "wins": "10", "Driver": {"driverId": "antonelli", "code": "ANT", "givenName": "Kimi", "familyName": "Antonelli"}, "Constructors": [{"name": "Mercedes"}]},
        {"position": "2", "points": "316", "wins": "4", "Driver": {"driverId": "verstappen", "code": "VER", "givenName": "Max", "familyName": "Verstappen"}, "Constructors": [{"name": "Red Bull"}]},
        {"position": "3", "points": "282", "wins": "3", "Driver": {"driverId": "russell", "code": "RUS", "givenName": "George", "familyName": "Russell"}, "Constructors": [{"name": "Mercedes"}]},
        {"position": "4", "points": "275", "wins": "1", "Driver": {"driverId": "hamilton", "code": "HAM", "givenName": "Lewis", "familyName": "Hamilton"}, "Constructors": [{"name": "Ferrari"}]},
        {"position": "5", "points": "274", "wins": "3", "Driver": {"driverId": "norris", "code": "NOR", "givenName": "Lando", "familyName": "Norris"}, "Constructors": [{"name": "McLaren"}]},
        {"position": "6", "points": "256", "wins": "1", "Driver": {"driverId": "leclerc", "code": "LEC", "givenName": "Charles", "familyName": "Leclerc"}, "Constructors": [{"name": "Ferrari"}]},
        {"position": "7", "points": "182", "wins": "0", "Driver": {"driverId": "piastri", "code": "PIA", "givenName": "Oscar", "familyName": "Piastri"}, "Constructors": [{"name": "McLaren"}]},
        {"position": "8", "points": "126", "wins": "0", "Driver": {"driverId": "hadjar", "code": "HAD", "givenName": "Isack", "familyName": "Hadjar"}, "Constructors": [{"name": "Red Bull"}]},
    ],
    "constructorStandings": [
        {"position": "1", "points": "709", "wins": "13", "Constructor": {"constructorId": "mercedes", "name": "Mercedes"}},
        {"position": "2", "points": "531", "wins": "2", "Constructor": {"constructorId": "ferrari", "name": "Ferrari"}},
        {"position": "3", "points": "456", "wins": "4", "Constructor": {"constructorId": "red_bull", "name": "Red Bull"}},
        {"position": "4", "points": "456", "wins": "3", "Constructor": {"constructorId": "mclaren", "name": "McLaren"}},
        {"position": "5", "points": "116", "wins": "0", "Constructor": {"constructorId": "rb", "name": "RB F1 Team"}},
        {"position": "6", "points": "87", "wins": "0", "Constructor": {"constructorId": "alpine", "name": "Alpine F1 Team"}},
    ],
    "races": [
        {"season": "2026", "round": "21", "raceName": "Las Vegas Grand Prix", "date": "2026-11-22", "time": "04:00:00Z", "Circuit": {"circuitName": "Las Vegas Strip Street Circuit", "Location": {"country": "USA"}}},
        {"season": "2026", "round": "22", "raceName": "Qatar Grand Prix", "date": "2026-11-29", "time": "16:00:00Z", "Circuit": {"circuitName": "Lusail International Circuit", "Location": {"country": "Qatar"}}},
        {"season": "2026", "round": "23", "raceName": "Abu Dhabi Grand Prix", "date": "2026-12-06", "time": "13:00:00Z", "Circuit": {"circuitName": "Yas Marina Circuit", "Location": {"country": "UAE"}}},
    ],
    "nextRace": {"season": "2026", "round": "23", "raceName": "Abu Dhabi Grand Prix", "date": "2026-12-06", "time": "13:00:00Z", "Circuit": {"circuitName": "Yas Marina Circuit", "Location": {"country": "UAE"}}},
    "lastRace": {"season": "2026", "round": "22", "raceName": "Qatar Grand Prix", "date": "2026-11-29", "time": "16:00:00Z", "Circuit": {"circuitName": "Lusail International Circuit", "Location": {"country": "Qatar"}}},
}


def _parse_race_date(race: dict) -> Optional[date]:
    d = (race or {}).get("date")
    if not d:
        return None
    try:
        return datetime.strptime(d, "%Y-%m-%d").date()
    except Exception:
        return None


async def get_f1_overview(season: str = "current") -> dict[str, Any]:
    """
    Returns a compact snapshot for UI + AI prompts.
    Uses Jolpica F1 (Ergast-compatible) as primary source, with labeled snapshot fallback if unreachable.
    """
    settings = get_settings()
    try:
        driver = await ergast_fetcher.get_driver_standings(season=season)
        constructor = await ergast_fetcher.get_constructor_standings(season=season)
        races = await ergast_fetcher.get_race_schedule(season=season)
    except UpstreamServiceError as exc:
        if not settings.enable_snapshot_fallback:
            raise
        logger.warning("Live Jolpica API unreachable (%s); serving labeled offline snapshot", exc.detail)
        return {
            **SNAPSHOT_2026_OVERVIEW,
            "generatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
            "fallbackReason": exc.detail,
        }

    today = date.today()
    races_with_dates = [(r, _parse_race_date(r)) for r in races]

    next_race = None
    last_race = None
    for r, rd in races_with_dates:
        if rd and rd >= today and next_race is None:
            next_race = r
        if rd and rd < today:
            last_race = r

    return {
        "season": season,
        "generatedAt": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "dataSource": "live_jolpica",
        "isFallback": False,
        "driverStandings": driver,
        "constructorStandings": constructor,
        "races": races,
        "nextRace": next_race,
        "lastRace": last_race,
    }


def format_overview_for_prompt(overview: dict[str, Any], *, top_n: int = 10) -> str:
    """Produce a short plaintext context blob for LLM prompting."""
    season = overview.get("season", "current")
    generated_at = overview.get("generatedAt", "")
    data_source = overview.get("dataSource", "live_jolpica")

    driver = overview.get("driverStandings") or []
    constructor = overview.get("constructorStandings") or []
    next_race = overview.get("nextRace") or {}
    last_race = overview.get("lastRace") or {}

    def fmt_driver(d: dict) -> str:
        drv = d.get("Driver") or {}
        code = drv.get("code") or f"{drv.get('familyName', '')}".upper()
        return f"P{d.get('position')} {code} {d.get('points')}pts"

    def fmt_constructor(c: dict) -> str:
        cons = c.get("Constructor") or {}
        name = cons.get("name") or cons.get("constructorId") or "UNK"
        return f"P{c.get('position')} {name} {c.get('points')}pts"

    def fmt_race(r: dict) -> str:
        if not r:
            return "None"
        return f"{r.get('raceName')} (Round {r.get('round')}, {r.get('date')})"

    drivers_line = " · ".join(fmt_driver(x) for x in driver[:top_n]) or "No data"
    constructors_line = " · ".join(fmt_constructor(x) for x in constructor[:top_n]) or "No data"

    return "\n".join(
        [
            f"F1 overview (season={season}, source={data_source}, generatedAt={generated_at})",
            f"Next race: {fmt_race(next_race)}",
            f"Last race: {fmt_race(last_race)}",
            f"Driver standings (top {top_n}): {drivers_line}",
            f"Constructor standings (top {top_n}): {constructors_line}",
        ]
    )
