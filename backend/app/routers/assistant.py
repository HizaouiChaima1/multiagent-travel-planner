"""Agent assistant (chat sur un voyage) et catalogue des outils réels."""
import os
import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.chat_agent import run_chat
from app.agents.events import start_run
from app.agents.real_tools import REGISTRY, TOOL_API, offline
from app.db import get_db
from app.models import Itinerary as ItineraryRow
from app.models import User
from app.routers.trips import get_owned_trip
from app.security import get_current_user
from app.sse import run_streaming

router = APIRouter(tags=["agents"])


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1)


@router.post("/trips/{trip_id}/chat")
def chat(
    trip_id: int,
    payload: ChatRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Pose une question à l'agent assistant ; réponse en direct (SSE) avec ses outils."""
    trip = get_owned_trip(trip_id, db, user)
    row = db.scalar(
        select(ItineraryRow).where(ItineraryRow.trip_id == trip.id).order_by(ItineraryRow.id.desc()).limit(1)
    )
    trip_info = {
        "destination": trip.destination,
        "date_depart": trip.departure_date,
        "date_retour": trip.return_date,
        "voyageurs": trip.travelers,
        "budget_eur": trip.budget,
    }
    itinerary = row.payload if row else None
    messages = [m.model_dump() for m in payload.messages]
    return StreamingResponse(
        run_streaming(lambda trace: run_chat(trip_info, itinerary, messages)),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("/tools")
def list_tools(user: User = Depends(get_current_user)):
    """Outils réels disponibles pour les agents (page « Outils » du frontend)."""
    out = []
    for name, spec in REGISTRY.items():
        api, host, needs_key = TOOL_API[name]
        out.append({
            "name": name,
            "description": spec["description"],
            "api": api,
            "host": host,
            "needs_key": needs_key,
            "key_configured": bool(os.getenv("TAVILY_API_KEY")) if needs_key else None,
            "example": spec["params"],
            "used_by": TOOL_USERS.get(name, []),
        })
    return {"offline": offline(), "groq": bool(os.getenv("GROQ_API_KEY")), "tools": out}


TOOL_USERS = {
    "get_weather": ["meteo", "assistant"],
    "web_search": ["explorateur", "assistant"],
    "wikipedia_summary": ["explorateur", "assistant"],
    "geocode_city": ["meteo", "programme", "assistant"],
    "geocode_place": ["programme"],
    "exchange_rate": ["explorateur", "budget", "assistant"],
    "country_info": ["explorateur", "assistant"],
}


class ToolRun(BaseModel):
    params: dict = Field(default_factory=dict)


@router.post("/tools/{name}/run")
def run_tool(name: str, payload: ToolRun, user: User = Depends(get_current_user)):
    """Teste un outil en direct depuis le frontend."""
    spec = REGISTRY.get(name)
    if spec is None:
        raise HTTPException(status_code=404, detail="Outil inconnu.")
    start_run()
    started = time.perf_counter()
    try:
        result = spec["fn"](**payload.params, agent="test")
    except TypeError as exc:
        raise HTTPException(status_code=422, detail=f"Paramètres invalides : {exc}") from exc
    return {"tool": name, "ms": round((time.perf_counter() - started) * 1000), "result": result}
