"""Agent explorateur : se renseigne sur la destination avec des outils RÉELS.

  1. Wikipédia          résumé et photo de la ville
  2. Recherche web      Tavily (événements, conseils du mois) - repli Wikipédia sans clé
  3. REST Countries     langue, monnaie, indicatif du pays
  4. Taux de change     EUR -> TND (le voyageur part de Tunis)
  5. LLM (Groq)         condense les résultats en 3 à 5 conseils sourcés

Il tourne en parallèle de l'agent météo et transmet ses découvertes au planificateur.
"""
import json
import logging
import re
import time

from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from app.agents.events import emit, handoff, thought
from app.agents.llm import get_chat_llm
from app.agents.real_tools import (
    CITY_COUNTRY,
    country_info_impl,
    exchange_rate_impl,
    web_search_impl,
    wikipedia_summary_impl,
)
from app.schemas import AgentStep, Insights, Tip

logger = logging.getLogger("travel.agents.research")
AGENT = "explorateur"
MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
          "septembre", "octobre", "novembre", "décembre"]


class ResearchTips(BaseModel):
    tips: list[Tip] = Field(description="3 à 5 conseils concrets, chacun avec l'URL de sa source")


def _llm_tips(llm, city: str, month: str, results: list[dict], answer: str) -> list[Tip] | None:
    if llm is None or not results:
        return None
    prompt = [
        SystemMessage(
            "Tu es l'agent explorateur d'une application de voyage. À partir UNIQUEMENT des "
            "résultats de recherche fournis, écris 3 à 5 conseils courts et concrets (une phrase) "
            "pour un voyageur tunisien. Chaque conseil reprend l'URL exacte de sa source. "
            "N'invente rien qui ne soit pas dans les résultats. Réponds en français."
        ),
        HumanMessage(json.dumps({"ville": city, "mois": month, "resume_moteur": answer,
                                 "resultats": results}, ensure_ascii=False)),
    ]
    urls = {r["url"] for r in results}
    for attempt, method in enumerate(("json_schema", "function_calling"), start=1):
        try:
            out = llm.with_structured_output(ResearchTips, method=method).invoke(prompt)
            tips = [t for t in out.tips if t.text][:5]
            for t in tips:  # une URL inventée est retirée
                if t.url not in urls:
                    t.url = None
            if tips:
                return tips
        except Exception as exc:
            logger.warning("research LLM attempt %d failed: %s", attempt, str(exc)[:200])
    thought(AGENT, "Le LLM n'a pas pu produire de conseils structurés : je garde les extraits de la recherche.")
    return None


def _clean_snippet(result: dict) -> Tip:
    """Extrait de recherche lisible : sans balises Markdown ni texte coupé au milieu d'un mot."""
    text = re.sub(r"[#*_`>|]+", " ", result.get("snippet") or "")
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s", text)
    short = " ".join(sentences[:2]) if sentences else text
    if len(short) > 220:
        short = short[:220].rsplit(" ", 1)[0] + "…"
    title = re.sub(r"\s*[|–-]\s*[^|–-]+$", "", result.get("title") or "").strip()
    return Tip(text=f"{title} : {short}" if title else short, url=result.get("url"))


def _french_summary(llm, city: str, text: str) -> str | None:
    """Le résumé fourni par Tavily est souvent en anglais : 3 phrases en français, sans ajout."""
    if llm is None:
        return None
    try:
        thought(AGENT, "Le résumé de la ville est en anglais : je demande au LLM une version française fidèle.")
        out = llm.invoke([
            SystemMessage("Résume ce texte en français en 3 phrases, sans rien ajouter qui n'y figure pas."),
            HumanMessage(f"Ville : {city}\n\n{text[:2500]}"),
        ])
        return (out.content or "").strip() or None
    except Exception as exc:
        logger.warning("summary translation failed: %s", exc)
        return None


def research_node(state: dict) -> dict:
    started = time.perf_counter()
    trip = state["trip"]
    city = trip["destination"]
    month = MONTHS[trip["departure_date"].month - 1]
    emit("agent_start", AGENT, task="Se renseigner sur la destination (web, Wikipédia, pays, devise)")
    thought(AGENT, f"Avant de planifier {city}, je rassemble : un résumé de la ville, ce qu'il "
                   f"y a à faire en {month}, les infos pratiques du pays et le taux EUR → TND.")

    wiki = wikipedia_summary_impl(city=city, agent=AGENT)
    query = f"que faire à {city} en {month} {trip['departure_date'].year} événements conseils"
    search = web_search_impl(query=query, agent=AGENT)
    code = CITY_COUNTRY.get(city, "")
    country = country_info_impl(code=code, agent=AGENT) if code else {"ok": False}
    rate = exchange_rate_impl(base="EUR", target="TND", agent=AGENT)

    results = search.get("results", []) if search.get("ok") else []
    provider = search.get("provider")
    if not search.get("ok"):
        thought(AGENT, f"Recherche web impossible : {search.get('error')}. "
                       "Ajoutez une clé TAVILY_API_KEY pour activer la recherche en direct.")
    thought(AGENT, f"Recherche via {provider} : {len(results)} résultats. "
                   + ("Je demande au LLM d'en tirer des conseils sourcés." if results else ""))
    tips = _llm_tips(get_chat_llm(temperature=0.2), city, month, results, search.get("answer", ""))
    if tips is None:
        tips = [_clean_snippet(r) for r in results[:4]]

    summary = wiki.get("extract") if wiki.get("ok") else None
    if summary and "Tavily" in (wiki.get("provider") or ""):
        summary = _french_summary(get_chat_llm(temperature=0.2), city, summary) or summary

    insights = Insights(
        summary=summary,
        image=wiki.get("image") if wiki.get("ok") else None,
        wiki_url=wiki.get("url") if wiki.get("ok") else None,
        tips=tips,
        search_provider=provider,
        country={k: v for k, v in country.items() if k != "ok"} if country.get("ok") else None,
        rate_eur_tnd=rate.get("rate") if rate.get("ok") else None,
    )
    rate_txt = f"1 € = {insights.rate_eur_tnd:.3f} TND" if insights.rate_eur_tnd else "taux indisponible"
    lang = ", ".join((insights.country or {}).get("languages") or []) or "?"
    message = f"{len(tips)} conseils trouvés, langue : {lang}, {rate_txt}."
    thought(AGENT, f"Synthèse : {message}")
    handoff(AGENT, "planificateur", f"Contexte destination prêt ({rate_txt}).")
    handoff(AGENT, "budget", f"Taux de change pour afficher le coût en dinars : {rate_txt}.")
    ms = round((time.perf_counter() - started) * 1000)
    emit("agent_end", AGENT, ms=ms, summary=message)
    return {"insights": insights, "steps": [AgentStep(agent=AGENT, message=message, duration_ms=ms)]}
