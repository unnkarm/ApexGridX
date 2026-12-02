"""
ergast_fetcher.py
Fetches and caches F1 data from Jolpica F1 (the active Ergast-compatible API)
with optional secondary fallback URL, durable cache, and structured errors.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from cache import get_cached, set_cached
from config import get_settings
from services.errors import (
    UpstreamRateLimitError,
    UpstreamServiceError,
    UpstreamTimeoutError,
    UpstreamUnavailableError,
)

logger = logging.getLogger("apexgrid.jolpica")

_USER_AGENT = "ApexGrid/2.0 (https://github.com/ApexGridX)"


async def _get_json(url: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=12.0, headers={"User-Agent": _USER_AGENT}) as client:
        try:
            resp = await client.get(url)
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("jolpica", f"Timed out fetching {url}") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("jolpica", f"Connection error fetching F1 data: {exc}") from exc

    if resp.status_code == 429:
        raise UpstreamRateLimitError("jolpica", "Jolpica F1 API rate limit reached")
    if resp.status_code >= 500:
        raise UpstreamUnavailableError("jolpica", f"Jolpica F1 API returned HTTP {resp.status_code}")
    if resp.status_code == 404:
        return {}
    if resp.status_code >= 400:
        raise UpstreamServiceError("jolpica", f"Upstream returned HTTP {resp.status_code}", status_code=502)

    try:
        return resp.json()
    except ValueError as exc:
        raise UpstreamServiceError("jolpica", "Invalid JSON returned by F1 data API", status_code=502) from exc


async def fetch(path: str, ttl_hours: int | None = None) -> dict[str, Any]:
    """Fetch from Jolpica F1 API with durable cache and optional mirror fallback."""
    settings = get_settings()
    ttl_s = max(60, (ttl_hours if ttl_hours is not None else settings.ergast_cache_ttl_hours) * 3600)
    clean_path = path.lstrip("/")
    cache_key = f"jolpica:{clean_path}"

    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    bases = [settings.jolpica_base]
    if settings.ergast_fallback_base:
        bases.append(settings.ergast_fallback_base)

    last_exc: UpstreamServiceError | None = None
    for base in bases:
        url = f"{base}/{clean_path}"
        if "?" in url:
            path_part, qs = url.split("?", 1)
            if not path_part.endswith(".json"):
                path_part = f"{path_part}.json"
            url = f"{path_part}?{qs}"
        elif not url.endswith(".json"):
            url = f"{url}.json"

        try:
            data = await _get_json(url)
            if data:
                set_cached(cache_key, data, ttl_seconds=ttl_s)
            return data
        except UpstreamServiceError as exc:
            last_exc = exc
            logger.warning("Upstream fetch failed for %s: %s", url, exc.detail)

    assert last_exc is not None
    raise last_exc


# ── Convenience wrappers ──────────────────────────────────────────────────


async def get_driver_standings(season: str = "current") -> list[dict[str, Any]]:
    data = await fetch(f"{season}/driverStandings", ttl_hours=1)
    lists = (data.get("MRData") or {}).get("StandingsTable", {}).get("StandingsLists", [])
    return lists[0].get("DriverStandings", []) if lists else []


async def get_constructor_standings(season: str = "current") -> list[dict[str, Any]]:
    data = await fetch(f"{season}/constructorStandings", ttl_hours=1)
    lists = (data.get("MRData") or {}).get("StandingsTable", {}).get("StandingsLists", [])
    return lists[0].get("ConstructorStandings", []) if lists else []


async def get_race_schedule(season: str = "current") -> list[dict[str, Any]]:
    data = await fetch(f"{season}", ttl_hours=12)
    return (data.get("MRData") or {}).get("RaceTable", {}).get("Races", [])


async def get_race_results(season: str, round_num: int) -> dict[str, Any]:
    data = await fetch(f"{season}/{round_num}/results", ttl_hours=168)
    races = (data.get("MRData") or {}).get("RaceTable", {}).get("Races", [])
    return races[0] if races else {}


async def get_pit_stops(season: str, round_num: int) -> list[dict[str, Any]]:
    data = await fetch(f"{season}/{round_num}/pitstops?limit=100", ttl_hours=168)
    races = (data.get("MRData") or {}).get("RaceTable", {}).get("Races", [])
    return races[0].get("PitStops", []) if races else []


async def get_lap_times(season: str, round_num: int, limit: int = 100) -> dict[str, Any]:
    data = await fetch(f"{season}/{round_num}/laps?limit={limit}", ttl_hours=168)
    return (data.get("MRData") or {}).get("RaceTable", {})


async def get_qualifying_results(season: str, round_num: int) -> dict[str, Any]:
    data = await fetch(f"{season}/{round_num}/qualifying", ttl_hours=168)
    races = (data.get("MRData") or {}).get("RaceTable", {}).get("Races", [])
    return races[0] if races else {}


async def get_driver_info(driver_id: str) -> dict[str, Any]:
    data = await fetch(f"drivers/{driver_id}", ttl_hours=720)
    drivers = (data.get("MRData") or {}).get("DriverTable", {}).get("Drivers", [])
    return drivers[0] if drivers else {}


async def get_driver_seasons(driver_id: str) -> list[dict[str, Any]]:
    data = await fetch(f"drivers/{driver_id}/seasons", ttl_hours=168)
    return (data.get("MRData") or {}).get("SeasonTable", {}).get("Seasons", [])


async def get_driver_results(driver_id: str, limit: int = 10) -> list[dict[str, Any]]:
    data = await fetch(f"drivers/{driver_id}/results?limit={limit}", ttl_hours=24)
    return (data.get("MRData") or {}).get("RaceTable", {}).get("Races", [])
