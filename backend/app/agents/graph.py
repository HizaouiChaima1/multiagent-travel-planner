"""Orchestrateur LangGraph (US08) : 5 agents, dont 2 en parallèle avec des outils réels.

    START -+-> meteo -------+
           +-> explorateur -+-> planner -> activities -> budget -> END
                                               ^           |
                                               +-----------+  (programme gratuit si trop cher)

Chaque agent publie ses pensées, ses appels d'outils et ses messages aux autres agents sur le
bus d'événements (agents/events.py) : le frontend les affiche en direct (flux SSE).

L'état partagé garde la demande, l'itinéraire, le mode d'activités et le journal des étapes,
renvoyé au frontend pour montrer ce que chaque agent a fait.
"""
import logging
import operator
import time
from functools import partial
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.activities import schedule_activities
from app.agents.budget import recost, review_budget
from app.agents.events import emit, handoff, thought
from app.agents.planner import planner_node
from app.agents.real_tools import geocode_city_impl, geocode_place_impl
from app.agents.research_agent import research_node
from app.agents.weather_agent import weather_node
from app.schemas import AgentStep, DayWeather, Insights, Itinerary, Place

logger = logging.getLogger("travel.agents.graph")

MODE_LABEL = {"normal": "", "free": " (activités gratuites)"}


class TripState(TypedDict, total=False):
    trip: dict[str, Any]
    itinerary: Itinerary
    mode: str  # "normal" ou "free" (voir agents/activities.py)
    adjusted: bool  # l'agent budget a déjà modifié l'itinéraire
    done: bool
    steps: Annotated[list[AgentStep], operator.add]
    weather: list[DayWeather]  # agent météo
    weather_source: str | None
    insights: Insights | None  # agent explorateur


def _step(agent: str, message: str, started: float) -> list[AgentStep]:
    duration_ms = round((time.perf_counter() - started) * 1000)
    logger.info("agent=%s duration_ms=%d %s", agent, duration_ms, message)
    return [AgentStep(agent=agent, message=message, duration_ms=duration_ms)]


def planner_step(state: TripState, llm) -> TripState:
    started = time.perf_counter()
    result = planner_node(state, llm)
    insights = state.get("insights")
    if insights is not None:
        insights = insights.model_copy(update={"weather_source": state.get("weather_source")})
    it = result["itinerary"].model_copy(
        update={"weather": state.get("weather") or [], "insights": insights}
    )
    origin = "choix de l'IA (Groq)" if result["source"] == "llm" else "secours : données simulées"
    message = (
        f"Vols {it.outbound_flight.airline} et {it.return_flight.airline}, "
        f"hôtel {it.hotel.name} ({it.nights} nuits) - {origin}."
    )
    return {"itinerary": it, "mode": "normal", "steps": _step("planificateur", message, started)}


def activities_step(state: TripState) -> TripState:
    started = time.perf_counter()
    agent = "programme"
    it, mode = state["itinerary"], state["mode"]
    emit("agent_start", agent, task="Répartir les activités jour par jour" + MODE_LABEL[mode])
    rainy = [w for w in it.weather if w.rainy]
    if mode == "free":
        thought(agent, "L'agent budget m'a demandé un programme moins cher : uniquement des activités gratuites.")
    remaining = max(it.budget - it.cost.flights - it.cost.hotel, 0)
    thought(agent, f"Enveloppe activités : {remaining:g} € pour {it.travelers} voyageur(s). "
                   "Je varie les catégories, 30 min entre deux activités, rien pendant les vols.")
    if rainy:
        thought(agent, "Message de l'agent météo reçu : les jours "
                       + ", ".join(f"{w.date:%d/%m}" for w in rainy)
                       + " je ne place que des activités en intérieur.")
    emit("tool_call", agent, tool="search_activities", api="Catalogue simulé (mock)", host="local",
         args={"ville": it.destination, "mode": mode})
    t = time.perf_counter()
    it = recost(it.model_copy(update={"days": schedule_activities(it, mode)}))
    count = sum(len(day.activities) for day in it.days)
    emit("tool_result", agent, tool="search_activities", ok=True,
         ms=round((time.perf_counter() - t) * 1000), preview=f"{count} activités placées")
    indoor_on_rain = sum(
        1 for day in it.days if day.date in {w.date for w in rainy}
        for slot in day.activities if slot.activity.setting == "indoor"
    )
    message = f"{count} activités réparties sur {len(it.days)} jours{MODE_LABEL[mode]}."
    if rainy:
        message += f" {indoor_on_rain} en intérieur les jours de pluie."
    handoff(agent, "budget", f"Programme prêt ({count} activités, {it.cost.activities:g} €). Vérifie le total.")
    ms = round((time.perf_counter() - started) * 1000)
    emit("agent_end", agent, ms=ms, summary=message)
    return {"itinerary": it, "steps": _step(agent, message, started)}


def budget_step(state: TripState) -> TripState:
    started = time.perf_counter()
    agent = "budget"
    emit("agent_start", agent, task="Vérifier le coût total et ajuster si besoin")
    it = state["itinerary"]
    thought(agent, f"Total actuel : vols {it.cost.flights:g} € + hôtel {it.cost.hotel:g} € + "
                   f"activités {it.cost.activities:g} € = {it.cost.total:g} € pour un budget de {it.budget:g} €.")
    decision = review_budget(
        state["itinerary"], state["trip"], state["mode"], state.get("adjusted", False)
    )
    rate = it.insights.rate_eur_tnd if it.insights else None
    if rate:
        thought(agent, f"Avec le taux de l'explorateur : {decision.itinerary.cost.total:g} € ≈ "
                       f"{decision.itinerary.cost.total * rate:,.0f} TND.")
    thought(agent, decision.message)
    if decision.next_mode:
        handoff(agent, "programme", "Trop cher : refais le programme avec des activités gratuites.")
    ms = round((time.perf_counter() - started) * 1000)
    emit("agent_end", agent, ms=ms, summary=decision.message)
    update: TripState = {
        "itinerary": decision.itinerary,
        "done": decision.next_mode is None,
        "steps": _step(agent, decision.message, started),
    }
    if decision.next_mode:
        update["mode"] = decision.next_mode
        update["adjusted"] = True
    return update


def build_travel_graph(llm):
    graph = StateGraph(TripState)
    graph.add_node("meteo", weather_node)
    graph.add_node("explorateur", research_node)
    graph.add_node("planner", partial(planner_step, llm=llm))
    graph.add_node("activities", activities_step)
    graph.add_node("budget", budget_step)
    graph.add_edge(START, "meteo")  # les deux agents d'enquête partent en parallèle
    graph.add_edge(START, "explorateur")
    graph.add_edge(["meteo", "explorateur"], "planner")  # le planificateur attend les deux
    graph.add_edge("planner", "activities")
    graph.add_edge("activities", "budget")
    graph.add_conditional_edges("budget", lambda s: END if s["done"] else "activities")
    return graph.compile()


def locate_places(it: Itinerary) -> list[Place]:
    """Positions de la ville, de l'hôtel et des activités pour la carte (OpenStreetMap)."""
    agent = "programme"
    geo = geocode_city_impl(city=it.destination, agent=agent)
    if not geo.get("ok"):
        return []
    lat, lon = geo["lat"], geo["lon"]
    places = [Place(name=it.destination, kind="city", lat=lat, lon=lon)]
    targets = [(it.hotel.name, "hotel")]
    seen = set()
    for day in it.days:
        for slot in day.activities:
            if slot.activity.name not in seen:
                seen.add(slot.activity.name)
                targets.append((slot.activity.name, "activity"))
    targets = targets[:6]  # Nominatim : 1 requête/s, on se limite à l'hôtel + 5 activités
    thought(agent, f"Je place l'hôtel et {len(targets) - 1} activités sur la carte (géocodage OpenStreetMap).")

    def locate(target):
        name, kind = target
        res = geocode_place_impl(name=name, city=it.destination, lat=lat, lon=lon, agent=agent)
        if res.get("ok") and res.get("lat") is not None:
            return Place(name=name, kind=kind, lat=res["lat"], lon=res["lon"], approx=res.get("approx", False))
        return None

    found = [locate(t) for t in targets]  # séquentiel : Nominatim impose 1 requête/s
    return places + [p for p in found if p is not None]


def plan_trip(trip: dict, llm) -> Itinerary:
    """Lance les cinq agents et renvoie l'itinéraire final avec le journal et la trace."""
    state = build_travel_graph(llm).invoke({"trip": trip, "steps": []})
    it = state["itinerary"]
    try:
        places = locate_places(it)
    except Exception as exc:  # la carte est un bonus : jamais bloquante
        logger.warning("locate_places failed: %s", exc)
        places = []
    return it.model_copy(update={"steps": state["steps"], "places": places})
