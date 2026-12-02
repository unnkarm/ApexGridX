"""Secured GridBot AI and Bayesian strategy routes."""

from __future__ import annotations

import re
from fastapi import APIRouter, Depends, HTTPException, Request

from ai.race_explainer import get_gridbot_response_with_meta
from auth import get_current_user
from models import User
from rate_limit import enforce_ai_quotas, rate_limiter
from schemas import ChatRequest, StrategyRequest, validate_round, validate_season
from services import ergast_fetcher
from services.bayesian_tyre_model import evaluate_strategy
from services.errors import UpstreamServiceError
from services.f1_context import format_overview_for_prompt, get_f1_overview

router = APIRouter(prefix="/api/ai", tags=["ai"])

_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _sanitize_text(text: str) -> str:
    return _CTRL_RE.sub("", text).strip()


@router.post("/chat")
async def ai_chat(
    req: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
):
    """
    Authenticated, rate-limited GridBot AI chat endpoint.
    """
    enforce_ai_quotas(user.id, _client_ip(request))

    messages = [
        {"role": m.role, "content": _sanitize_text(m.content)}
        for m in req.messages
    ]

    extra_context_parts: list[str] = []
    if req.race_context:
        cleaned_ctx = _sanitize_text(req.race_context)
        if cleaned_ctx:
            extra_context_parts.append(f"User race context: {cleaned_ctx}")

    try:
        overview = await get_f1_overview(season="current")
        extra_context_parts.append(format_overview_for_prompt(overview, top_n=10))
    except UpstreamServiceError:
        pass

    result = await get_gridbot_response_with_meta(
        messages,
        extra_context="\n\n".join(p for p in extra_context_parts if p),
    )

    return {
        "reply": result["reply"],
        "model": result["model"],
        "status": "ok",
    }


@router.get("/predict/next")
async def predict_next_race(
    request: Request,
    user: User = Depends(get_current_user),
):
    """
    Authenticated, rate-limited next-race AI prediction grounded in live F1 standings.
    """
    enforce_ai_quotas(user.id, _client_ip(request))

    overview = await get_f1_overview(season="current")
    ctx = format_overview_for_prompt(overview, top_n=10)
    next_race = overview.get("nextRace") or {}
    race_name = next_race.get("raceName") or "the next race"
    circuit = (next_race.get("Circuit") or {}).get("circuitName") or ""
    when = next_race.get("date") or ""

    prompt = (
        f"Predict the winner of {race_name}.\n"
        f"Circuit: {circuit}\n"
        f"Date: {when}\n\n"
        "Return:\n"
        "- Likely winner (1 sentence)\n"
        "- Dark horse (1 sentence)\n"
        "- Key strategic factor (1 sentence)\n"
        "Under 90 words."
    )

    result = await get_gridbot_response_with_meta(
        [{"role": "user", "content": prompt}],
        extra_context=ctx,
    )
    return {
        "race": {"name": race_name, "circuit": circuit, "date": when},
        "prediction": result["reply"],
        "model": result["model"],
        "dataSource": overview.get("dataSource", "live_jolpica"),
    }


@router.post("/strategy")
async def strategy_prediction(req: StrategyRequest, request: Request):
    """
    Pit stop strategy predictor powered by the Kalman-filter BayesianTyreModel.
    """
    rate_limiter.enforce(
        key=f"strategy:ip:{_client_ip(request)}:min",
        limit=60,
        window_seconds=60,
        detail="Strategy prediction rate limit exceeded.",
    )
    gap_ahead = req.gap_ahead if req.gap_ahead is not None else req.gap_to_behind
    return evaluate_strategy(
        driver_code=req.driver_code,
        current_lap=req.current_lap,
        total_laps=req.total_laps,
        compound_str=req.current_compound.value,
        condition_str=req.track_condition.value,
        gap_ahead=gap_ahead,
        observed_lap_times=req.observed_lap_times,
        base_pace_s=req.base_pace_s,
    )


@router.get("/race-summary/{season}/{round}")
async def race_summary(season: str, round: int, request: Request):
    """
    Race summary built from real Jolpica/Ergast race results.
    """
    rate_limiter.enforce(
        key=f"summary:ip:{_client_ip(request)}:min",
        limit=30,
        window_seconds=60,
        detail="Race summary rate limit exceeded.",
    )
    s = validate_season(season)
    r = validate_round(round)
    results = await ergast_fetcher.get_race_results(season=s, round_num=r)
    if not results:
        raise HTTPException(status_code=404, detail="Race results not found")

    res_list = results.get("Results", [])
    top3 = res_list[:3]
    winner_driver = top3[0]["Driver"] if top3 else {}
    winner_name = f"{winner_driver.get('givenName', '')} {winner_driver.get('familyName', '')}".strip() or "Unknown"

    summary_data = {
        "race": results.get("raceName"),
        "circuit": (results.get("Circuit") or {}).get("circuitName"),
        "date": results.get("date"),
        "winner": winner_name,
        "podium": [
            f"{item['Driver'].get('givenName', '')} {item['Driver'].get('familyName', '')}".strip()
            for item in top3
            if item.get("Driver")
        ],
        "fastest_lap": next(
            (
                item["Driver"].get("familyName")
                for item in res_list
                if (item.get("FastestLap") or {}).get("rank") == "1"
            ),
            None,
        ),
    }

    return {
        "summary": summary_data,
        "narrative": (
            f"{summary_data['winner']} won the {summary_data['race']} at {summary_data['circuit']}, "
            f"leading {', '.join(summary_data['podium'][1:]) or 'the field'}."
        ),
        "dataSource": "live_jolpica",
    }
