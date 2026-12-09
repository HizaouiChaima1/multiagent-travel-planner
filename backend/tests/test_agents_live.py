"""Agents visibles : flux SSE en direct, trace enregistrée, outils réels (hors ligne en test)."""
import json

from tests.test_itineraries import make_trip


def _events(response) -> list[dict]:
    return [json.loads(line[5:]) for line in response.text.splitlines() if line.startswith("data:")]


def test_stream_shows_parallel_agents_tools_and_handoffs(client, monkeypatch):
    monkeypatch.setenv("PLANNER_MOCK", "1")
    trip_id = make_trip(client)
    r = client.post("/itineraries/generate/stream", json={"trip_id": trip_id})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    events = _events(r)
    types = {e["type"] for e in events}
    assert {"agent_start", "thought", "tool_call", "tool_result", "handoff", "agent_end"} <= types
    started = [e["agent"] for e in events if e["type"] == "agent_start"]
    assert set(started[:2]) == {"meteo", "explorateur"}  # les deux enquêteurs partent ensemble
    assert ("meteo", "programme") in {(e["agent"], e.get("to")) for e in events if e["type"] == "handoff"}
    done = events[-1]
    assert done["type"] == "done"
    it = done["itinerary"]
    assert it["weather"] and it["insights"]["rate_eur_tnd"] and it["places"]
    assert len(it["trace"]) > 20
    # l'itinéraire enregistré garde la trace (onglet « Agents » rejouable)
    saved = client.get(f"/trips/{trip_id}/itinerary").json()
    assert saved["id"] == it["id"] and len(saved["trace"]) == len(it["trace"])


def test_rainy_days_get_indoor_activities_only(client, monkeypatch):
    monkeypatch.setenv("PLANNER_MOCK", "1")
    trip_id = make_trip(client)
    it = client.post("/itineraries/generate", json={"trip_id": trip_id}).json()
    rainy = {w["date"] for w in it["weather"] if w["rainy"]}
    assert rainy  # la météo hors ligne prévoit de la pluie le 2e jour
    for day in it["days"]:
        if day["date"] in rainy:
            assert all(s["activity"]["setting"] == "indoor" for s in day["activities"])


def test_tools_catalogue_and_live_run(client):
    body = client.get("/tools").json()
    names = {t["name"] for t in body["tools"]}
    assert {"get_weather", "web_search", "exchange_rate", "country_info"} <= names
    r = client.post("/tools/exchange_rate/run", json={"params": {"base": "EUR", "target": "TND"}})
    assert r.status_code == 200 and r.json()["result"]["rate"] > 0
    assert client.post("/tools/inconnu/run", json={"params": {}}).status_code == 404


def test_chat_without_llm_returns_clear_error(client):
    trip_id = make_trip(client)
    r = client.post(f"/trips/{trip_id}/chat", json={"messages": [{"role": "user", "content": "Météo ?"}]})
    last = _events(r)[-1]
    assert last["type"] == "error" and "Groq" in last["message"]
