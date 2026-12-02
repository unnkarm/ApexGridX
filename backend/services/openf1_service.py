"""
openf1_service.py
Real Formula 1 telemetry, stints, weather, race control, track outline, and
leaderboard data via the OpenF1 API (https://api.openf1.org/v1).
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any, Optional

import httpx

from cache import get_cached, set_cached
from config import get_settings
from services.bayesian_tyre_model import TrackCondition, TyreCompound, create_model
from services.errors import UpstreamServiceError, UpstreamTimeoutError, UpstreamUnavailableError

logger = logging.getLogger("apexgrid.openf1")

_USER_AGENT = "ApexGrid/2.0"


async def _fetch_openf1(endpoint: str, params: dict[str, Any], ttl_seconds: int = 1800) -> list[dict[str, Any]]:
    settings = get_settings()
    qs = "&".join(f"{k}={v}" for k, v in sorted(params.items()) if v is not None)
    cache_key = f"openf1:{endpoint}:{qs}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    url = f"{settings.openf1_base}/{endpoint.lstrip('/')}"
    async with httpx.AsyncClient(timeout=15.0, headers={"User-Agent": _USER_AGENT}) as client:
        try:
            resp = await client.get(url, params=params)
        except httpx.TimeoutException as exc:
            raise UpstreamTimeoutError("openf1", f"OpenF1 request timed out: {endpoint}") from exc
        except httpx.RequestError as exc:
            raise UpstreamUnavailableError("openf1", f"OpenF1 connection failed: {exc}") from exc

    if resp.status_code >= 500:
        raise UpstreamUnavailableError("openf1", f"OpenF1 returned HTTP {resp.status_code}")
    if resp.status_code == 404:
        return []
    if resp.status_code >= 400:
        raise UpstreamServiceError("openf1", f"OpenF1 returned HTTP {resp.status_code}", status_code=502)

    data = resp.json()
    if isinstance(data, list):
        set_cached(cache_key, data, ttl_seconds=ttl_seconds)
        return data
    return []


async def get_latest_race_session(year: Optional[int] = None) -> Optional[dict[str, Any]]:
    params: dict[str, Any] = {"session_type": "Race"}
    if year is not None:
        params["year"] = year
    sessions = await _fetch_openf1("sessions", params, ttl_seconds=3600)
    if not sessions:
        sessions = await _fetch_openf1("sessions", {"session_key": "latest"}, ttl_seconds=900)
        return sessions[0] if sessions else None
    now_iso = datetime.utcnow().isoformat()
    completed = [s for s in sessions if (s.get("date_start") or "") <= now_iso and not s.get("is_cancelled")]
    return completed[-1] if completed else sessions[-1]


async def get_race_session_for_date(
    year: int = 2026,
    race_date: Optional[str] = None,
    circuit_hint: Optional[str] = None,
) -> Optional[dict[str, Any]]:
    sessions = await _fetch_openf1("sessions", {"session_type": "Race", "year": year}, ttl_seconds=3600)
    if not sessions:
        return None
    if race_date:
        for s in sessions:
            if (s.get("date_start") or "").startswith(race_date):
                return s
    if circuit_hint:
        hint = circuit_hint.lower()
        for s in sessions:
            loc = (s.get("location") or "").lower()
            short = (s.get("circuit_short_name") or "").lower()
            country = (s.get("country_name") or "").lower()
            if (loc and loc in hint) or (short and short in hint) or (country and country in hint):
                return s
    return None


async def get_session_dashboard(
    session_key: Optional[int] = None,
    year: int = 2026,
    race_date: Optional[str] = None,
    circuit_hint: Optional[str] = None,
) -> dict[str, Any]:
    """
    Assemble real session telemetry overview from OpenF1:
    - session metadata
    - drivers
    - weather (latest reading)
    - tyre stints enriched with BayesianTyreModel degradation %
    - race events from race_control + pit stops
    - track outline from leader's representative lap /location
    """
    session = None
    if session_key is None and (race_date or circuit_hint):
        session = await get_race_session_for_date(year=year, race_date=race_date, circuit_hint=circuit_hint)
        if session:
            session_key = int(session["session_key"])
    if session_key is None:
        session = await get_latest_race_session(year=year)
        if not session:
            raise UpstreamUnavailableError("openf1", "No OpenF1 session available")
        session_key = int(session["session_key"])
    elif session is None:
        rows = await _fetch_openf1("sessions", {"session_key": session_key}, ttl_seconds=3600)
        session = rows[0] if rows else {"session_key": session_key}

    drivers = await _fetch_openf1("drivers", {"session_key": session_key}, ttl_seconds=86400)
    driver_by_num = {int(d["driver_number"]): d for d in drivers if d.get("driver_number") is not None}

    weather_rows = await _fetch_openf1("weather", {"session_key": session_key}, ttl_seconds=1800)
    latest_weather = weather_rows[-1] if weather_rows else None

    stints_raw = await _fetch_openf1("stints", {"session_key": session_key}, ttl_seconds=3600)
    laps_raw = await _fetch_openf1("laps", {"session_key": session_key}, ttl_seconds=3600)
    race_control = await _fetch_openf1("race_control", {"session_key": session_key}, ttl_seconds=3600)
    pit_rows = await _fetch_openf1("pit", {"session_key": session_key}, ttl_seconds=3600)
    pos_rows = await _fetch_openf1("position", {"session_key": session_key}, ttl_seconds=3600)
    interval_rows = await _fetch_openf1("intervals", {"session_key": session_key}, ttl_seconds=3600)

    # Latest position & interval per driver
    latest_pos: dict[int, int] = {}
    for p in pos_rows:
        dn = p.get("driver_number")
        if dn is not None and p.get("position") is not None:
            latest_pos[int(dn)] = int(p["position"])

    latest_interval: dict[int, dict[str, Any]] = {}
    for iv in interval_rows:
        dn = iv.get("driver_number")
        if dn is not None:
            latest_interval[int(dn)] = iv

    # Group laps per driver
    laps_by_driver: dict[int, list[dict[str, Any]]] = {}
    max_lap = 0
    for lp in laps_raw:
        dn = lp.get("driver_number")
        ln = lp.get("lap_number") or 0
        if ln > max_lap:
            max_lap = int(ln)
        if dn is not None:
            laps_by_driver.setdefault(int(dn), []).append(lp)

    # Track condition for Bayesian model
    rainfall = (latest_weather or {}).get("rainfall", 0) or 0
    track_cond = TrackCondition.WET if rainfall > 0 else TrackCondition.DRY

    # Group stints per driver and run BayesianTyreModel on real lap times
    stints_by_driver: dict[int, list[dict[str, Any]]] = {}
    for st in stints_raw:
        dn = st.get("driver_number")
        if dn is not None:
            stints_by_driver.setdefault(int(dn), []).append(st)

    strategies: list[dict[str, Any]] = []
    ordered_drivers = sorted(
        driver_by_num.keys(),
        key=lambda num: latest_pos.get(num, 99),
    )

    for num in ordered_drivers[:10]:
        drv = driver_by_num[num]
        code = drv.get("name_acronym") or str(num)
        drv_stints = sorted(stints_by_driver.get(num, []), key=lambda s: s.get("stint_number", 0))
        drv_laps = {int(l["lap_number"]): l for l in laps_by_driver.get(num, []) if l.get("lap_number")}
        valid_durations = [
            float(l["lap_duration"])
            for l in drv_laps.values()
            if l.get("lap_duration") and not l.get("is_pit_out_lap")
        ]
        base_pace = min(valid_durations) if valid_durations else 90.0

        computed_stints = []
        for st in drv_stints:
            compound_raw = (st.get("compound") or "MEDIUM").upper()
            try:
                compound_enum = TyreCompound(compound_raw)
            except ValueError:
                compound_enum = TyreCompound.MEDIUM

            lap_start = int(st.get("lap_start") or 1)
            lap_end = int(st.get("lap_end") or lap_start)
            stint_len = max(1, lap_end - lap_start + 1)

            model = create_model(compound_enum.value, track_cond.value)
            for idx, ln in enumerate(range(lap_start, lap_end + 1), start=1):
                lp_row = drv_laps.get(ln)
                obs = float(lp_row["lap_duration"]) if lp_row and lp_row.get("lap_duration") else (base_pace + idx * 0.04)
                model.update(observed_lap_time=obs, base_pace=base_pace, lap=idx)

            computed_stints.append(
                {
                    "stint": int(st.get("stint_number") or len(computed_stints) + 1),
                    "compound": compound_enum.value,
                    "lap_start": lap_start,
                    "lap_end": lap_end,
                    "laps": stint_len,
                    "deg": round(model.deg_percentage(), 1),
                    "degradation_s": round(model.state.alpha, 3),
                }
            )
        if computed_stints:
            strategies.append(
                {
                    "driver": code,
                    "driver_number": num,
                    "team": drv.get("team_name") or "",
                    "color": f"#{drv['team_colour']}" if drv.get("team_colour") else "#e10600",
                    "stints": computed_stints,
                }
            )

    # Leaderboard from latest positions/intervals/stints
    leaderboard: list[dict[str, Any]] = []
    for num in ordered_drivers[:20]:
        drv = driver_by_num[num]
        iv = latest_interval.get(num, {})
        drv_stints = sorted(stints_by_driver.get(num, []), key=lambda s: s.get("stint_number", 0))
        current_tyre = (drv_stints[-1].get("compound") if drv_stints else None) or "MEDIUM"
        gap_val = iv.get("gap_to_leader")
        int_val = iv.get("interval")
        pos = latest_pos.get(num, 99)
        if pos == 1:
            gap_str = "LEADER"
            int_str = "—"
        else:
            gap_str = f"+{gap_val:.1f}s" if isinstance(gap_val, (int, float)) else (str(gap_val) if gap_val else "—")
            int_str = f"+{int_val:.1f}s" if isinstance(int_val, (int, float)) else (str(int_val) if int_val else "—")
        leaderboard.append(
            {
                "position": pos,
                "driver_number": num,
                "code": drv.get("name_acronym") or str(num),
                "name": drv.get("full_name") or drv.get("broadcast_name") or "",
                "team": drv.get("team_name") or "",
                "color": f"#{drv['team_colour']}" if drv.get("team_colour") else "#e10600",
                "tyre": current_tyre.upper(),
                "gap": gap_str,
                "interval": int_str,
                "lap": max_lap,
            }
        )

    # Race events from race_control + pit stops + fastest lap
    events: list[dict[str, Any]] = []
    for rc in race_control:
        msg = (rc.get("message") or "").strip()
        if not msg:
            continue
        cat = (rc.get("category") or "").lower()
        flag = (rc.get("flag") or "").upper()
        lap_num = int(rc.get("lap_number") or 1)
        etype = "incident"
        icon = "🚩"
        if "SAFETY CAR" in msg.upper() or cat == "safetycar":
            etype = "sc"
            icon = "🚨"
        elif "DRS ENABLED" in msg.upper() or cat == "drs":
            etype = "drs"
            icon = "💨"
        elif flag == "GREEN" or "GREEN LIGHT" in msg.upper():
            etype = "start"
            icon = "🚦"
        elif flag == "CHEQUERED":
            etype = "finish"
            icon = "🏁"
        events.append({"lap": lap_num, "type": etype, "desc": msg, "icon": icon})

    for pit in pit_rows[:12]:
        dn = pit.get("driver_number")
        code = (driver_by_num.get(int(dn)) or {}).get("name_acronym", str(dn)) if dn is not None else "CAR"
        dur = pit.get("pit_duration")
        dur_txt = f" ({dur:.1f}s)" if isinstance(dur, (int, float)) else ""
        events.append(
            {
                "lap": int(pit.get("lap_number") or 1),
                "type": "pit",
                "desc": f"{code} pits{dur_txt}",
                "icon": "🔧",
            }
        )

    # Fastest lap event
    timed_laps = [l for l in laps_raw if l.get("lap_duration") and not l.get("is_pit_out_lap")]
    if timed_laps:
        fastest = min(timed_laps, key=lambda l: float(l["lap_duration"]))
        dn = int(fastest["driver_number"])
        code = (driver_by_num.get(dn) or {}).get("name_acronym", str(dn))
        dur = float(fastest["lap_duration"])
        mins = int(dur // 60)
        secs = dur % 60
        events.append(
            {
                "lap": int(fastest.get("lap_number") or 1),
                "type": "fastest",
                "desc": f"{code} sets fastest lap — {mins}:{secs:06.3f}",
                "icon": "⏱️",
            }
        )

    events.sort(key=lambda e: e["lap"])
    # Deduplicate / trim to concise timeline
    events = events[:30]

    # Representative track outline from leader's lap 5 (or mid-race lap)
    track_points = await _get_track_outline(session_key, ordered_drivers[0] if ordered_drivers else None, laps_by_driver)

    return {
        "dataSource": "live_openf1",
        "isFallback": False,
        "session": {
            "session_key": session_key,
            "name": session.get("session_name", "Race"),
            "circuit": session.get("circuit_short_name") or session.get("location") or "",
            "country": session.get("country_name") or "",
            "year": session.get("year"),
            "date_start": session.get("date_start"),
            "total_laps": max_lap or 57,
        },
        "weather": {
            "air_temp": (latest_weather or {}).get("air_temperature"),
            "track_temp": (latest_weather or {}).get("track_temperature"),
            "humidity": (latest_weather or {}).get("humidity"),
            "wind_speed": (latest_weather or {}).get("wind_speed"),
            "wind_direction": (latest_weather or {}).get("wind_direction"),
            "rainfall": rainfall,
        },
        "leaderboard": leaderboard,
        "strategies": strategies,
        "events": events,
        "trackOutline": track_points,
    }


async def _get_track_outline(
    session_key: int,
    driver_number: Optional[int],
    laps_by_driver: dict[int, list[dict[str, Any]]],
) -> list[dict[str, float]]:
    if driver_number is None:
        return []
    cache_key = f"openf1:track_outline:{session_key}"
    cached = get_cached(cache_key)
    if cached is not None:
        return cached

    drv_laps = [
        l
        for l in laps_by_driver.get(driver_number, [])
        if l.get("date_start") and l.get("lap_duration") and not l.get("is_pit_out_lap")
    ]
    if not drv_laps:
        return []

    sample_lap = drv_laps[min(4, len(drv_laps) - 1)]
    try:
        start_dt = datetime.fromisoformat(sample_lap["date_start"].replace("Z", "+00:00"))
        end_dt = start_dt + timedelta(seconds=float(sample_lap["lap_duration"]) + 2.0)
        loc_rows = await _fetch_openf1(
            "location",
            {
                "session_key": session_key,
                "driver_number": driver_number,
                "date>": start_dt.isoformat(),
                "date<": end_dt.isoformat(),
            },
            ttl_seconds=86400,
        )
    except Exception as exc:
        logger.debug("Track outline fetch skipped: %s", exc)
        return []

    if len(loc_rows) < 10:
        return []

    step = max(1, len(loc_rows) // 120)
    sampled = loc_rows[::step]
    xs = [float(p["x"]) for p in sampled if p.get("x") is not None and p.get("y") is not None]
    ys = [float(p["y"]) for p in sampled if p.get("x") is not None and p.get("y") is not None]
    if not xs or not ys:
        return []

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    span = max(max_x - min_x, max_y - min_y, 1.0)
    # Normalize to SVG viewBox (640 x 260, centered around 320, 210)
    scale = 220.0 / span
    cx = (min_x + max_x) / 2.0
    cy = (min_y + max_y) / 2.0
    normalized = [
        {"x": round(320.0 + (x - cx) * scale * 1.4, 1), "y": round(210.0 - (y - cy) * scale, 1)}
        for x, y in zip(xs, ys)
    ]
    set_cached(cache_key, normalized, ttl_seconds=86400)
    return normalized


async def get_driver_lap_telemetry(
    session_key: int,
    driver_number: int,
    lap_number: Optional[int] = None,
) -> dict[str, Any]:
    """Fetch real car telemetry (/car_data) for one lap of a driver."""
    laps = await _fetch_openf1(
        "laps",
        {"session_key": session_key, "driver_number": driver_number},
        ttl_seconds=3600,
    )
    valid_laps = [l for l in laps if l.get("date_start") and l.get("lap_duration")]
    if not valid_laps:
        return {"dataSource": "live_openf1", "points": [], "lap": None}

    target_lap = None
    if lap_number is not None:
        target_lap = next((l for l in valid_laps if int(l.get("lap_number") or 0) == lap_number), None)
    if target_lap is None:
        non_out = [l for l in valid_laps if not l.get("is_pit_out_lap")]
        target_lap = min(non_out or valid_laps, key=lambda l: float(l["lap_duration"]))

    start_dt = datetime.fromisoformat(target_lap["date_start"].replace("Z", "+00:00"))
    end_dt = start_dt + timedelta(seconds=float(target_lap["lap_duration"]))
    car_rows = await _fetch_openf1(
        "car_data",
        {
            "session_key": session_key,
            "driver_number": driver_number,
            "date>": start_dt.isoformat(),
            "date<": end_dt.isoformat(),
        },
        ttl_seconds=86400,
    )
    step = max(1, len(car_rows) // 80)
    sampled = car_rows[::step]
    points = [
        {
            "idx": idx,
            "speed": int(r.get("speed") or 0),
            "gear": int(r.get("n_gear") or 1),
            "throttle": int(r.get("throttle") or 0),
            "brake": int(r.get("brake") or 0),
            "rpm": int(r.get("rpm") or 0),
            "drs": int(r.get("drs") or 0),
        }
        for idx, r in enumerate(sampled)
    ]
    return {
        "dataSource": "live_openf1",
        "isFallback": False,
        "session_key": session_key,
        "driver_number": driver_number,
        "lap_number": int(target_lap.get("lap_number") or 1),
        "lap_duration": float(target_lap.get("lap_duration") or 0.0),
        "points": points,
    }
