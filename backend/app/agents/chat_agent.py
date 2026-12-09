"""Agent assistant (chat) : répond aux questions sur le voyage en choisissant lui-même ses outils.

Boucle ReAct classique : le LLM (Groq) raisonne, décide d'appeler un ou plusieurs outils réels
(météo, recherche web, Wikipédia, devise, pays...) ou le catalogue d'activités, lit les
résultats, puis répond. Chaque étape est publiée en direct : raisonnement du modèle
(reasoning de gpt-oss), appels d'outils, réponse finale.
"""
import json
import logging

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from app.agents.events import emit, thought
from app.agents.llm import get_chat_llm
from app.agents.real_tools import CHAT_TOOLS, TOOL_API
from app.agents.tools import search_activities

logger = logging.getLogger("travel.agents.chat")
AGENT = "assistant"
MAX_ROUNDS = 5


def _system_prompt(trip: dict, itinerary: dict | None) -> str:
    context = {
        "voyage": {k: str(v) for k, v in trip.items()},
        "depart": "Tunis",
    }
    if itinerary:
        context["itineraire"] = {
            "hotel": itinerary["hotel"]["name"],
            "vols": [itinerary["outbound_flight"]["airline"], itinerary["return_flight"]["airline"]],
            "cout_total_eur": itinerary["cost"]["total"],
            "jours": [
                {"date": d["date"], "activites": [s["activity"]["name"] for s in d["activities"]]}
                for d in itinerary["days"]
            ],
        }
    return (
        "Tu es l'agent assistant d'une application de voyage (départ de Tunis). Tu réponds en "
        "français, de façon concise et concrète, aux questions du voyageur sur SON voyage.\n"
        "Utilise tes outils dès qu'une information est réelle et récente (météo, événements, "
        "taux de change, infos pays) : n'invente jamais de chiffres. Cite les URL des sources "
        "venant de la recherche web. Les dates sont au format YYYY-MM-DD.\n"
        "Mise en forme : pas de tableau ni de titre ; phrases courtes et listes à puces « - », "
        "gras avec **...**, 150 mots au plus.\n"
        "Contexte du voyage :\n" + json.dumps(context, ensure_ascii=False)
    )


def run_chat(trip: dict, itinerary: dict | None, messages: list[dict]) -> dict:
    llm = get_chat_llm(temperature=0.3, timeout=30)
    if llm is None:
        return {"type": "error", "agent": AGENT,
                "message": "Assistant indisponible : clé Groq absente (GROQ_API_KEY) ou mode hors ligne."}
    tools = {t.name: t for t in CHAT_TOOLS + [search_activities]}
    model = llm.bind_tools(list(tools.values()))
    history = [SystemMessage(_system_prompt(trip, itinerary))]
    for m in messages[-10:]:
        history.append(HumanMessage(m["content"]) if m["role"] == "user" else AIMessage(m["content"]))

    emit("agent_start", AGENT, task="Répondre à la question")
    for round_ in range(1, MAX_ROUNDS + 1):
        emit("llm_call", AGENT, model="Groq", purpose=f"tour {round_} : raisonner et choisir les outils")
        try:
            reply: AIMessage = model.invoke(history)
        except Exception as exc:
            logger.warning("chat LLM failed: %s", exc)
            return {"type": "error", "agent": AGENT, "message": f"Le LLM n'a pas répondu ({type(exc).__name__})."}
        reasoning = reply.additional_kwargs.get("reasoning_content")
        if reasoning:
            thought(AGENT, reasoning.strip()[:1500])
        history.append(reply)
        if not reply.tool_calls:
            emit("agent_end", AGENT, summary="réponse prête")
            return {"type": "answer", "agent": AGENT, "text": reply.content}
        for call in reply.tool_calls:
            name = call["name"]
            if name not in tools:
                history.append(ToolMessage(f"Outil inconnu : {name}", tool_call_id=call["id"]))
                continue
            if name == "search_activities":  # outil du catalogue simulé : on le trace ici
                emit("tool_call", AGENT, tool=name, args=call["args"], api="Catalogue simulé (mock)", host="local")
                result = json.dumps(tools[name].invoke(call["args"]), ensure_ascii=False)[:4000]
                emit("tool_result", AGENT, tool=name, ok=True, ms=0, preview=result[:600])
            else:  # les outils réels publient eux-mêmes tool_call / tool_result
                try:
                    result = tools[name].invoke(call["args"])
                except Exception as exc:  # mauvais arguments fournis par le LLM
                    result = json.dumps({"ok": False, "error": str(exc)[:200]})
                    emit("tool_result", AGENT, tool=name, ok=False, ms=0, preview=result,
                         api=TOOL_API.get(name, ("", "", False))[0])
            history.append(ToolMessage(result, tool_call_id=call["id"]))
    return {"type": "answer", "agent": AGENT,
            "text": "Je n'ai pas pu conclure en 5 étapes. Pouvez-vous préciser la question ?"}
