"""Agent météo : consulte la météo RÉELLE (Open-Meteo) des jours du séjour.

Il tourne en parallèle de l'agent explorateur, au début du graphe, puis transmet à l'agent
programme la liste des jours pluvieux : ces jours-là, le programme privilégie l'intérieur.
"""
import time

from app.agents.events import emit, handoff, thought
from app.agents.real_tools import get_weather_impl
from app.schemas import AgentStep, DayWeather

AGENT = "meteo"


def weather_node(state: dict) -> dict:
    started = time.perf_counter()
    trip = state["trip"]
    emit("agent_start", AGENT, task="Consulter la météo réelle des jours du séjour")
    thought(AGENT, f"Je cherche la météo de {trip['destination']} du "
                   f"{trip['departure_date']:%d/%m} au {trip['return_date']:%d/%m}. "
                   "Si un jour est pluvieux, le programme devra éviter l'extérieur.")
    result = get_weather_impl(
        city=trip["destination"], start=trip["departure_date"].isoformat(),
        end=trip["return_date"].isoformat(), agent=AGENT,
    )
    weather: list[DayWeather] = []
    source = None
    if result.get("ok"):
        source = result.get("source")
        weather = [DayWeather.model_validate(d) for d in result["days"]]
        rainy = [w for w in weather if w.rainy]
        temps = f"{min(w.t_min for w in weather):g}–{max(w.t_max for w in weather):g} °C"
        if "an dernier" in (source or ""):
            thought(AGENT, "Le séjour est à plus de 16 jours : pas de prévision fiable. "
                           "J'utilise le climat observé aux mêmes dates l'an dernier.")
        if rainy:
            days_txt = ", ".join(f"{w.date:%d/%m} ({w.rain_prob:g} %)" for w in rainy)
            thought(AGENT, f"Températures {temps}. Jours à risque de pluie : {days_txt}.")
            message = f"Pluie probable le {days_txt} : mets des activités en intérieur ces jours-là."
        else:
            thought(AGENT, f"Températures {temps}, pas de jour pluvieux : l'extérieur est possible.")
            message = "Aucun jour pluvieux : extérieur possible tous les jours."
    else:
        thought(AGENT, f"L'API météo n'a pas répondu ({result.get('error')}). "
                       "Je laisse le programme sans contrainte météo.")
        message = "Météo indisponible : pas de contrainte."
    handoff(AGENT, "programme", message)
    ms = round((time.perf_counter() - started) * 1000)
    emit("agent_end", AGENT, ms=ms, summary=message)
    return {
        "weather": weather,
        "weather_source": source,
        "steps": [AgentStep(agent=AGENT, message=message, duration_ms=ms)],
    }
