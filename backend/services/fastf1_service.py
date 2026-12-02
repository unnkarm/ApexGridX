"""
fastf1_service.py
Real FastF1 integration for detailed session sector/telemetry data and tyre stints.
Uses the configured durable CACHE_DIR (never relative to CWD).
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any, Optional

from cache import get_cached, set_cached
from config import get_settings

logger = logging.getLogger("apexgrid.fastf1")


def _load_fastf1_lap_telemetry_sync(year: int, grand_prix: int | str, driver_code: str) -> dict[str, Any]:
    import fastf1

    settings = get_settings()
    ff1_cache = Path(settings.cache_dir) / "fastf1"
    ff1_cache.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(ff1_cache))

    session = fastf1.get_session(year, grand_prix, "R")
    session.load(laps=True, telemetry=True, weather=True, messages=False)

    laps = session.laps.pick_drivers(driver_code.upper())
    if laps.empty:
        return {"dataSource": "fastf1", "isFallback": False, "points": [], "lap_number": None}

    fastest = laps.pick_fastest()
    tel = fastest.get_telemetry()
    step = max(1, len(tel) // 80)
    sampled = tel.iloc[::step]

    points = [
        {
            "idx": idx,
            "dist": round(float(row.get("Distance", 0.0)), 1),
            "speed": int(row.get("Speed", 0)),
            "gear": int(row.get("nGear", 1)),
            "throttle": int(row.get("Throttle", 0)),
            "brake": int(bool(row.get("Brake", False))),
            "rpm": int(row.get("RPM", 0)),
            "drs": int(row.get("DRS", 0)),
        }
        for idx, (_, row) in enumerate(sampled.iterrows())
    ]

    lap_dur = fastest["LapTime"].total_seconds() if fastest.get("LapTime") is not None else 0.0
    return {
        "dataSource": "fastf1",
        "isFallback": False,
        "year": year,
        "grand_prix": str(grand_prix),
        "driver_code": driver_code.upper(),
        "lap_number": int(fastest["LapNumber"]),
        "lap_duration": round(lap_dur, 3),
        "compound": str(fastest.get("Compound") or "UNKNOWN"),
        "points": points,
    }


async def get_fastf1_lap_telemetry(
    year: int,
    grand_prix: int | str,
    driver_code: str,
) -> Optional[dict[str, Any]]:
    settings = get_settings()
    if not settings.enable_fastf1:
        return None

    cache_key = f"fastf1:tel:{year}:{grand_prix}:{driver_code.upper()}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    try:
        result = await asyncio.wait_for(
            asyncio.to_thread(_load_fastf1_lap_telemetry_sync, year, grand_prix, driver_code),
            timeout=25.0,
        )
        if result and result.get("points"):
            set_cached(cache_key, result, ttl_seconds=86400)
        return result
    except Exception as exc:
        logger.warning("FastF1 telemetry fetch failed (%s %s %s): %s", year, grand_prix, driver_code, exc)
        return None
