"""Formula 1 data routes (Jolpica F1, OpenF1, FastF1, and labeled fallback)."""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query

from config import get_settings
from schemas import (
    validate_driver_id,
    validate_limit,
    validate_round,
    validate_season,
)
from services import ergast_fetcher, fastf1_service, openf1_service
from services.errors import UpstreamServiceError
from services.f1_context import get_f1_overview

logger = logging.getLogger("apexgrid.f1_router")

router = APIRouter(tags=["f1"])

DEMO_TELEMETRY_FALLBACK = {
    "dataSource": "demo_fallback",
    "isFallback": True,
    "fallbackNotice": "Live OpenF1 telemetry is unavailable in this environment; displaying clearly marked demo snapshot.",
    "session": {
        "session_key": 0,
        "name": "Qatar Grand Prix (Demo Fallback)",
        "circuit": "Lusail",
        "country": "Qatar",
        "year": 2026,
        "total_laps": 57,
    },
    "weather": {
        "air_temp": 25.3,
        "track_temp": 29.7,
        "humidity": 56.5,
        "wind_speed": 1.7,
        "wind_direction": 148,
        "rainfall": 0,
    },
    "leaderboard": [
        {"position": 1, "driver_number": 12, "code": "ANT", "name": "Kimi Antonelli", "team": "Mercedes", "color": "#27F4D2", "tyre": "HARD", "gap": "LEADER", "interval": "—", "lap": 57},
        {"position": 2, "driver_number": 1, "code": "VER", "name": "Max Verstappen", "team": "Red Bull", "color": "#3671C6", "tyre": "HARD", "gap": "+2.4s", "interval": "+2.4s", "lap": 57},
        {"position": 3, "driver_number": 4, "code": "NOR", "name": "Lando Norris", "team": "McLaren", "color": "#FF8000", "tyre": "MEDIUM", "gap": "+5.1s", "interval": "+2.7s", "lap": 57},
        {"position": 4, "driver_number": 44, "code": "HAM", "name": "Lewis Hamilton", "team": "Ferrari", "color": "#E8002D", "tyre": "HARD", "gap": "+8.8s", "interval": "+3.7s", "lap": 57},
        {"position": 5, "driver_number": 63, "code": "RUS", "name": "George Russell", "team": "Mercedes", "color": "#27F4D2", "tyre": "HARD", "gap": "+11.6s", "interval": "+2.8s", "lap": 57},
        {"position": 6, "driver_number": 16, "code": "LEC", "name": "Charles Leclerc", "team": "Ferrari", "color": "#E8002D", "tyre": "MEDIUM", "gap": "+14.2s", "interval": "+2.6s", "lap": 57},
    ],
    "strategies": [
        {"driver": "ANT", "driver_number": 12, "team": "Mercedes", "color": "#27F4D2", "stints": [{"stint": 1, "compound": "MEDIUM", "lap_start": 1, "lap_end": 22, "laps": 22, "deg": 68.8, "degradation_s": 0.94}, {"stint": 2, "compound": "HARD", "lap_start": 23, "lap_end": 57, "laps": 35, "deg": 77.8, "degradation_s": 1.05}]},
        {"driver": "VER", "driver_number": 1, "team": "Red Bull", "color": "#3671C6", "stints": [{"stint": 1, "compound": "MEDIUM", "lap_start": 1, "lap_end": 20, "laps": 20, "deg": 62.5, "degradation_s": 0.88}, {"stint": 2, "compound": "HARD", "lap_start": 21, "lap_end": 57, "laps": 37, "deg": 82.2, "degradation_s": 1.12}]},
        {"driver": "NOR", "driver_number": 4, "team": "McLaren", "color": "#FF8000", "stints": [{"stint": 1, "compound": "SOFT", "lap_start": 1, "lap_end": 16, "laps": 16, "deg": 80.0, "degradation_s": 1.21}, {"stint": 2, "compound": "HARD", "lap_start": 17, "lap_end": 42, "laps": 26, "deg": 57.8, "degradation_s": 0.78}, {"stint": 3, "compound": "MEDIUM", "lap_start": 43, "lap_end": 57, "laps": 15, "deg": 46.9, "degradation_s": 0.63}]},
    ],
    "events": [
        {"lap": 1, "type": "start", "desc": "Green light — Lusail race start", "icon": "🚦"},
        {"lap": 16, "type": "pit", "desc": "NOR pits for Hard tyres", "icon": "🔧"},
        {"lap": 22, "type": "pit", "desc": "ANT pits for Hard tyres", "icon": "🔧"},
        {"lap": 42, "type": "fastest", "desc": "NOR sets fastest lap on fresh Mediums", "icon": "⏱️"},
        {"lap": 57, "type": "finish", "desc": "Chequered flag", "icon": "🏁"},
    ],
    "trackOutline": [],
}


@router.get("/api/standings/drivers")
async def driver_standings(season: str = "current"):
    s = validate_season(season)
    standings = await ergast_fetcher.get_driver_standings(season=s)
    if not standings:
        raise HTTPException(status_code=404, detail="No driver standings found for season")
    return standings


@router.get("/api/standings/constructors")
async def constructor_standings(season: str = "current"):
    s = validate_season(season)
    standings = await ergast_fetcher.get_constructor_standings(season=s)
    if not standings:
        raise HTTPException(status_code=404, detail="No constructor standings found for season")
    return standings


@router.get("/api/races")
async def race_schedule(season: str = "current"):
    s = validate_season(season)
    return await ergast_fetcher.get_race_schedule(season=s)


@router.get("/api/races/{round}/results")
async def race_results(round: int, season: str = "current"):
    s = validate_season(season)
    r = validate_round(round)
    race = await ergast_fetcher.get_race_results(season=s, round_num=r)
    if not race:
        raise HTTPException(status_code=404, detail="Race results not found")
    return race


@router.get("/api/races/{round}/laps")
async def race_laps(round: int, season: str = "current", limit: int = 100):
    s = validate_season(season)
    r = validate_round(round)
    lim = validate_limit(limit, maximum=100)
    data = await ergast_fetcher.get_lap_times(season=s, round_num=r, limit=lim)
    if not data:
        raise HTTPException(status_code=404, detail="Lap data not found")
    return data


@router.get("/api/races/{round}/pitstops")
async def pit_stops(round: int, season: str = "current"):
    s = validate_season(season)
    r = validate_round(round)
    return await ergast_fetcher.get_pit_stops(season=s, round_num=r)


@router.get("/api/drivers/{driver_id}/seasons")
async def driver_seasons(driver_id: str):
    d_id = validate_driver_id(driver_id)
    seasons = await ergast_fetcher.get_driver_seasons(d_id)
    if not seasons:
        raise HTTPException(status_code=404, detail="Driver not found")
    return seasons


@router.get("/api/drivers/{driver_id}/results")
async def driver_results(driver_id: str, limit: int = 10):
    d_id = validate_driver_id(driver_id)
    lim = validate_limit(limit, maximum=50)
    return await ergast_fetcher.get_driver_results(d_id, limit=lim)


@router.get("/api/f1/overview")
async def f1_overview(season: str = "current"):
    s = validate_season(season)
    return await get_f1_overview(season=s)


@router.get("/api/f1/points-progression")
async def points_progression(season: str = "current", last_n: int = Query(default=4, ge=1, le=10)):
    """Compute cumulative championship points progression across recent completed races."""
    s = validate_season(season)
    overview = await get_f1_overview(season=s)
    races = overview.get("races") or []
    standings = overview.get("driverStandings") or []
    top_codes = [
        (d.get("Driver") or {}).get("code")
        for d in standings[:5]
        if (d.get("Driver") or {}).get("code")
    ]

    if overview.get("isFallback"):
        return {
            "dataSource": "offline_snapshot",
            "isFallback": True,
            "drivers": top_codes,
            "progression": [
                {"race": "R20", "ANT": 382, "VER": 286, "RUS": 252, "HAM": 251, "NOR": 248},
                {"race": "R21", "ANT": 402, "VER": 301, "RUS": 267, "HAM": 263, "NOR": 261},
                {"race": "R22", "ANT": 427, "VER": 316, "RUS": 282, "HAM": 275, "NOR": 274},
            ],
        }

    last_round = int((overview.get("lastRace") or {}).get("round") or 0)
    if last_round <= 0:
        return {"dataSource": "live_jolpica", "isFallback": False, "drivers": top_codes, "progression": []}

    start_round = max(1, last_round - last_n + 1)
    progression = []
    for rnd in range(start_round, last_round + 1):
        try:
            ds_data = await ergast_fetcher.fetch(f"{s}/{rnd}/driverStandings", ttl_hours=24)
            lists = (ds_data.get("MRData") or {}).get("StandingsTable", {}).get("StandingsLists", [])
            rows = lists[0].get("DriverStandings", []) if lists else []
            race_obj = next((r for r in races if int(r.get("round") or 0) == rnd), None)
            label = ((race_obj or {}).get("raceName") or f"R{rnd}").replace(" Grand Prix", "")[:10]
            point_row: dict[str, Any] = {"race": label, "round": rnd}
            for item in rows:
                code = (item.get("Driver") or {}).get("code")
                if code in top_codes:
                    point_row[code] = float(item.get("points") or 0)
            progression.append(point_row)
        except UpstreamServiceError:
            continue

    return {
        "dataSource": "live_jolpica",
        "isFallback": False,
        "drivers": top_codes,
        "progression": progression,
    }


@router.get("/api/f1/telemetry/session")
async def telemetry_session(
    session_key: Optional[int] = Query(default=None, ge=1, le=999999),
    year: int = Query(default=2026, ge=2023, le=2030),
    round_num: Optional[int] = Query(default=None, ge=1, le=30),
):
    """Fetch real session telemetry overview (OpenF1), optionally resolved by 2026 round."""
    settings = get_settings()
    race_date: Optional[str] = None
    circuit_hint: Optional[str] = None
    race_meta: Optional[dict[str, Any]] = None

    if round_num is not None and session_key is None:
        try:
            schedule = await ergast_fetcher.get_race_schedule(season=str(year))
            race_meta = next((r for r in schedule if int(r.get("round") or 0) == round_num), None)
            if race_meta:
                race_date = race_meta.get("date")
                circuit_hint = (race_meta.get("Circuit") or {}).get("circuitName") or race_meta.get("raceName")
        except UpstreamServiceError:
            pass

    try:
        data = await openf1_service.get_session_dashboard(
            session_key=session_key,
            year=year,
            race_date=race_date,
            circuit_hint=circuit_hint,
        )
        if race_meta:
            data["raceMeta"] = race_meta
        return data
    except UpstreamServiceError as exc:
        if not settings.enable_snapshot_fallback:
            raise
        logger.warning("OpenF1 session unavailable (%s); returning labeled demo fallback", exc.detail)
        return {**DEMO_TELEMETRY_FALLBACK, "fallbackReason": exc.detail}


@router.get("/api/f1/telemetry/driver")
async def telemetry_driver(
    session_key: Optional[int] = Query(default=None, ge=0, le=999999),
    driver_number: int = Query(default=12, ge=1, le=99),
    driver_code: Optional[str] = Query(default=None, min_length=2, max_length=4),
    lap_number: Optional[int] = Query(default=None, ge=1, le=100),
    year: int = Query(default=2026, ge=2018, le=2030),
    round_num: int = Query(default=22, ge=1, le=30),
):
    """Fetch real car telemetry trace for a driver's lap (OpenF1 primary, FastF1 secondary, labeled fallback)."""
    settings = get_settings()
    if session_key and session_key > 0:
        try:
            res = await openf1_service.get_driver_lap_telemetry(
                session_key=session_key,
                driver_number=driver_number,
                lap_number=lap_number,
            )
            if res.get("points"):
                return res
        except UpstreamServiceError as exc:
            logger.warning("OpenF1 driver telemetry failed: %s", exc.detail)

    if driver_code and settings.enable_fastf1:
        ff1 = await fastf1_service.get_fastf1_lap_telemetry(year=year, grand_prix=round_num, driver_code=driver_code)
        if ff1 and ff1.get("points"):
            return ff1

    if not settings.enable_snapshot_fallback:
        raise HTTPException(status_code=503, detail="Telemetry upstream unavailable")

    # Deterministic, clearly labeled fallback trace when external APIs are offline
    import math

    points = [
        {
            "idx": i,
            "speed": int(135 + 185 * abs(math.sin(i * 0.25 + (driver_number % 5)))),
            "gear": max(2, min(8, int((135 + 185 * abs(math.sin(i * 0.25 + (driver_number % 5)))) / 42))),
            "throttle": int(40 + 60 * abs(math.sin(i * 0.25))),
            "brake": 1 if abs(math.sin(i * 0.25)) < 0.2 else 0,
            "drs": 12 if abs(math.sin(i * 0.25)) > 0.85 else 0,
        }
        for i in range(60)
    ]
    return {
        "dataSource": "demo_fallback",
        "isFallback": True,
        "session_key": session_key or 0,
        "driver_number": driver_number,
        "lap_number": lap_number or 32,
        "lap_duration": 84.312,
        "points": points,
    }
