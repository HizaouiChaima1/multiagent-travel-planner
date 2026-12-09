"""Outils RÉELS des agents : API gratuites appelées en direct sur Internet.

  geocode_city       Open-Meteo Geocoding    (sans clé)  coordonnées et pays d'une ville
  get_weather        Open-Meteo Forecast     (sans clé)  prévisions jour par jour
                     / Open-Meteo Archive                 (ou climat de l'an dernier si > 16 jours)
  web_search         Tavily Search           (clé gratuite TAVILY_API_KEY, repli Wikipedia)
  wikipedia_summary  Wikipédia REST          (sans clé)  résumé + photo de la ville
  geocode_place      Photon (OpenStreetMap)  (sans clé)  position d'un hôtel / d'une activité
  exchange_rate      open.er-api.com         (sans clé)  taux de change (EUR -> TND)
  country_info       REST Countries          (sans clé)  langue, monnaie, capitale, drapeau

Aucun outil ne lève d'exception : en cas d'erreur réseau il renvoie {"ok": False, "error": ...}
pour que les agents continuent (repli). Avec OFFLINE_TOOLS=1 (tests), réponses fixes sans réseau.
Chaque appel est publié sur le bus d'événements (tool_call / tool_result) avec sa durée.
"""
import functools
import json
import os
import time
from datetime import date, timedelta
from typing import Any, Callable
from urllib.parse import quote

import httpx
from langchain_core.tools import tool

from app.agents.events import emit

TIMEOUT = httpx.Timeout(6.0, connect=4.0)
HEADERS = {"User-Agent": "travel-planner-student-app/1.0"}

# Le pays de chaque ville du catalogue (évite les homonymes au géocodage).
CITY_COUNTRY = {
    "Paris": "FR", "Rome": "IT", "Barcelone": "ES", "Londres": "GB", "Istanbul": "TR",
    "Marrakech": "MA", "Lisbonne": "PT", "Berlin": "DE", "Amsterdam": "NL", "Prague": "CZ",
    "Dubaï": "AE", "Le Caire": "EG", "Tunis": "TN", "Vienne": "AT", "Madrid": "ES",
    "Athènes": "GR", "Bruxelles": "BE", "Budapest": "HU", "Genève": "CH", "Milan": "IT",
}

# Infos pratiques des pays du catalogue (REST Countries exige désormais une clé :
# table intégrée, complétée en direct par Open-Meteo pour la population et le fuseau).
COUNTRY_TABLE = {
    "FR": ("France", "Paris", ["français"], "EUR (euro)", "🇫🇷", "+33", "Europe", "Prise E (type C/E), 230 V", "Visa Schengen requis"),
    "IT": ("Italie", "Rome", ["italien"], "EUR (euro)", "🇮🇹", "+39", "Europe", "Prise L / F (type C/F/L), 230 V", "Visa Schengen requis"),
    "ES": ("Espagne", "Madrid", ["espagnol"], "EUR (euro)", "🇪🇸", "+34", "Europe", "Prise F (type C/F), 230 V", "Visa Schengen requis"),
    "GB": ("Royaume-Uni", "Londres", ["anglais"], "GBP (livre sterling)", "🇬🇧", "+44", "Europe", "Prise G (type G), 230 V", "Visa britannique requis"),
    "TR": ("Turquie", "Ankara", ["turc"], "TRY (livre turque)", "🇹🇷", "+90", "Europe / Asie", "Prise F (type C/F), 230 V", "Sans visa pour les Tunisiens (90 jours)"),
    "TN": ("Tunisie", "Tunis", ["arabe", "français (usage)"], "TND (dinar tunisien)", "🇹🇳", "+216", "Afrique", "Prise E/C (type C/E), 230 V", "Pays de départ"),
    "MA": ("Maroc", "Rabat", ["arabe", "amazighe", "français (usage)"], "MAD (dirham marocain)", "🇲🇦", "+212", "Afrique", "Prise E/C (type C/E), 220 V", "Sans visa pour les Tunisiens (90 jours)"),
    "PT": ("Portugal", "Lisbonne", ["portugais"], "EUR (euro)", "🇵🇹", "+351", "Europe", "Prise F (type C/F), 230 V", "Visa Schengen requis"),
    "DE": ("Allemagne", "Berlin", ["allemand"], "EUR (euro)", "🇩🇪", "+49", "Europe", "Prise F (type C/F), 230 V", "Visa Schengen requis"),
    "NL": ("Pays-Bas", "Amsterdam", ["néerlandais"], "EUR (euro)", "🇳🇱", "+31", "Europe", "Prise F (type C/F), 230 V", "Visa Schengen requis"),
    "GR": ("Grèce", "Athènes", ["grec"], "EUR (euro)", "🇬🇷", "+30", "Europe", "Prise F (type C/F), 230 V", "Visa Schengen requis"),
}

# Codes météo WMO -> libellé + icône
WMO = {
    0: ("Ciel dégagé", "☀️"), 1: ("Plutôt dégagé", "🌤️"), 2: ("Partiellement nuageux", "⛅"),
    3: ("Couvert", "☁️"), 45: ("Brouillard", "🌫️"), 48: ("Brouillard givrant", "🌫️"),
    51: ("Bruine légère", "🌦️"), 53: ("Bruine", "🌦️"), 55: ("Bruine forte", "🌧️"),
    61: ("Pluie faible", "🌦️"), 63: ("Pluie", "🌧️"), 65: ("Forte pluie", "🌧️"),
    71: ("Neige faible", "🌨️"), 73: ("Neige", "🌨️"), 75: ("Forte neige", "❄️"),
    80: ("Averses", "🌦️"), 81: ("Averses", "🌧️"), 82: ("Fortes averses", "⛈️"),
    95: ("Orage", "⛈️"), 96: ("Orage et grêle", "⛈️"), 99: ("Orage et grêle", "⛈️"),
}

TOOL_API = {
    "geocode_city": ("Open-Meteo Geocoding", "geocoding-api.open-meteo.com", False),
    "get_weather": ("Open-Meteo Forecast / Archive", "api.open-meteo.com", False),
    "web_search": ("Tavily Search (repli Wikipédia)", "api.tavily.com", True),
    "wikipedia_summary": ("Wikipédia REST (repli Tavily)", "fr.wikipedia.org", False),
    "geocode_place": ("Nominatim (OpenStreetMap)", "nominatim.openstreetmap.org", False),
    "exchange_rate": ("ExchangeRate-API (open)", "open.er-api.com", False),
    "country_info": ("Table pays + Open-Meteo", "geocoding-api.open-meteo.com", False),
}


def offline() -> bool:
    return os.getenv("OFFLINE_TOOLS") == "1"


def _get(url: str, **params) -> Any:
    with httpx.Client(timeout=TIMEOUT, headers=HEADERS, follow_redirects=True) as client:
        res = client.get(url, params=params or None)
        res.raise_for_status()
        return res.json()


def _preview(result: Any, limit: int = 600) -> str:
    text = json.dumps(result, ensure_ascii=False, default=str)
    return text if len(text) <= limit else text[:limit] + " …"


def traced(name: str) -> Callable:
    """Publie l'appel et le résultat de l'outil (pour la vue « agents en direct »)."""

    def decorator(fn: Callable) -> Callable:
        @functools.wraps(fn)
        def wrapper(*args, agent: str = "outil", **kwargs):
            api, host, _ = TOOL_API.get(name, ("Données simulées", "local", False))
            emit("tool_call", agent, tool=name, args=kwargs or list(args), api=api, host=host)
            started = time.perf_counter()
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:  # jamais d'exception vers l'agent
                result = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:200]}
            ms = round((time.perf_counter() - started) * 1000)
            ok = not (isinstance(result, dict) and result.get("ok") is False)
            emit("tool_result", agent, tool=name, ok=ok, ms=ms, preview=_preview(result),
                 offline=offline())
            return result

        return wrapper

    return decorator


# ---------------------------------------------------------------- implémentations

@traced("geocode_city")
def geocode_city_impl(city: str) -> dict:
    if offline():
        return {"ok": True, "name": city, "lat": 41.89, "lon": 12.49, "country_code": "IT",
                "country": "Italie", "timezone": "Europe/Rome"}
    data = _get("https://geocoding-api.open-meteo.com/v1/search",
                name=city, count=5, language="fr", format="json")
    results = data.get("results") or []
    wanted = CITY_COUNTRY.get(city)
    best = next((r for r in results if r.get("country_code") == wanted), results[0] if results else None)
    if not best:
        return {"ok": False, "error": f"Ville introuvable : {city}"}
    return {"ok": True, "name": best["name"], "lat": best["latitude"], "lon": best["longitude"],
            "country_code": best.get("country_code"), "country": best.get("country"),
            "timezone": best.get("timezone"), "population": best.get("population")}


@traced("get_weather")
def get_weather_impl(city: str, start: str, end: str) -> dict:
    start_d, end_d = date.fromisoformat(start), date.fromisoformat(end)
    if offline():
        days = []
        for i in range((end_d - start_d).days + 1):
            d = start_d + timedelta(days=i)
            rain = 75 if i == 1 else 10
            days.append({"date": d.isoformat(), "t_min": 8, "t_max": 15, "rain_prob": rain,
                         "precip_mm": 6.0 if rain > 50 else 0.0, "code": 63 if rain > 50 else 1,
                         "label": "Pluie" if rain > 50 else "Plutôt dégagé",
                         "icon": "🌧️" if rain > 50 else "🌤️", "rainy": rain > 50})
        return {"ok": True, "city": city, "source": "hors ligne (tests)", "days": days}

    geo = geocode_city_impl.__wrapped__(city)
    if not geo.get("ok"):
        return geo
    today = date.today()
    forecast = (end_d - today).days <= 15 and start_d >= today
    if forecast:
        url, src = "https://api.open-meteo.com/v1/forecast", "prévisions Open-Meteo"
        s, e = start_d, end_d
    else:  # trop loin pour une prévision : on regarde les mêmes dates l'an dernier
        url, src = "https://archive-api.open-meteo.com/v1/archive", "climat : mêmes dates l'an dernier"
        s, e = start_d.replace(year=start_d.year - 1), end_d.replace(year=end_d.year - 1)
    daily = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum"
    if forecast:
        daily += ",precipitation_probability_max"
    data = _get(url, latitude=geo["lat"], longitude=geo["lon"], daily=daily,
                timezone="auto", start_date=s.isoformat(), end_date=e.isoformat())
    d = data["daily"]
    days = []
    for i, _ in enumerate(d["time"]):
        precip = d["precipitation_sum"][i] or 0.0
        prob = (d.get("precipitation_probability_max") or [None] * len(d["time"]))[i]
        if prob is None:  # archive : pas de probabilité, on la déduit des mm tombés
            prob = 90 if precip >= 5 else 70 if precip >= 2 else 30 if precip >= 0.5 else 5
        code = d["weather_code"][i] or 0
        label, icon = WMO.get(code, ("Variable", "🌥️"))
        days.append({
            "date": (start_d + timedelta(days=i)).isoformat(),
            "t_min": round(d["temperature_2m_min"][i]), "t_max": round(d["temperature_2m_max"][i]),
            "rain_prob": prob, "precip_mm": round(precip, 1), "code": code,
            "label": label, "icon": icon, "rainy": prob >= 60 or precip >= 3,
        })
    return {"ok": True, "city": city, "source": src, "lat": geo["lat"], "lon": geo["lon"],
            "days": days}


def _wiki_search(query: str, limit: int = 5) -> list[dict]:
    data = _get("https://fr.wikipedia.org/w/api.php", action="query", list="search",
                srsearch=query, srlimit=limit, format="json", utf8=1)
    out = []
    for r in data.get("query", {}).get("search", []):
        snippet = r["snippet"].replace('<span class="searchmatch">', "").replace("</span>", "")
        out.append({"title": r["title"], "snippet": snippet,
                    "url": f"https://fr.wikipedia.org/wiki/{quote(r['title'].replace(' ', '_'))}"})
    return out


@traced("web_search")
def web_search_impl(query: str, max_results: int = 5) -> dict:
    if offline():
        return {"ok": True, "provider": "hors ligne (tests)", "query": query, "answer": "",
                "results": [{"title": "Exemple", "url": "https://example.org",
                             "snippet": "Résultat de test."}]}
    key = os.getenv("TAVILY_API_KEY")
    if key:
        data = _tavily(query, max_results)
        return {"ok": True, "provider": "Tavily", "query": query, "answer": data.get("answer") or "",
                "results": [{"title": r.get("title"), "url": r.get("url"),
                             "snippet": (r.get("content") or "")[:300]}
                            for r in data.get("results", [])]}
    try:
        return {"ok": True, "provider": "Wikipédia (pas de clé Tavily)", "query": query, "answer": "",
                "results": _wiki_search(query, max_results)}
    except httpx.HTTPError as exc:
        return {"ok": False, "provider": "aucun", "error": f"Pas de clé Tavily et Wikipédia indisponible ({exc})"}


def _tavily(query: str, max_results: int = 5, images: bool = False) -> dict:
    with httpx.Client(timeout=httpx.Timeout(15.0), headers=HEADERS) as client:
        res = client.post("https://api.tavily.com/search", json={
            "api_key": os.getenv("TAVILY_API_KEY"), "query": query, "max_results": max_results,
            "search_depth": "basic", "include_answer": True, "include_images": images,
        })
        res.raise_for_status()
        return res.json()


@traced("wikipedia_summary")
def wikipedia_summary_impl(city: str) -> dict:
    if offline():
        return {"ok": True, "title": city, "extract": f"{city} est une ville.", "image": None,
                "url": f"https://fr.wikipedia.org/wiki/{city}", "provider": "hors ligne (tests)"}
    try:
        data = _get(f"https://fr.wikipedia.org/api/rest_v1/page/summary/{quote(city.replace(' ', '_'))}")
        return {"ok": True, "title": data.get("title"), "extract": data.get("extract"),
                "description": data.get("description"), "provider": "Wikipédia",
                "image": (data.get("originalimage") or data.get("thumbnail") or {}).get("source"),
                "url": data.get("content_urls", {}).get("desktop", {}).get("page")}
    except httpx.HTTPError as exc:
        if not os.getenv("TAVILY_API_KEY"):
            return {"ok": False, "error": f"Wikipédia refuse la requête ({exc}) et pas de clé Tavily"}
    # Repli : Tavily fournit un résumé, une photo et la page Wikipédia comme source
    data = _tavily(f"{city} ville présentation histoire wikipedia", 3, images=True)
    results = data.get("results") or []
    wiki = next((r for r in results if "wikipedia" in (r.get("url") or "")), results[0] if results else {})
    return {"ok": True, "title": city, "extract": data.get("answer") or wiki.get("content"),
            "image": (data.get("images") or [None])[0], "url": wiki.get("url"),
            "provider": "Tavily (Wikipédia indisponible)"}


_nominatim_lock = __import__("threading").Lock()
_nominatim_last = [0.0]


@traced("geocode_place")
def geocode_place_impl(name: str, city: str, lat: float | None = None,
                       lon: float | None = None) -> dict:
    if offline():
        return {"ok": True, "name": name, "lat": lat or 41.9, "lon": lon or 12.5, "approx": True}
    params = {"q": f"{name}, {city}", "format": "json", "limit": 1, "accept-language": "fr"}
    if lat is not None and lon is not None:  # cherche dans un carré d'environ 30 km autour de la ville
        params.update(viewbox=f"{lon - 0.3},{lat + 0.2},{lon + 0.3},{lat - 0.2}", bounded=1)
    with _nominatim_lock:  # règle d'usage de Nominatim : 1 requête par seconde au plus
        wait = 1.05 - (time.monotonic() - _nominatim_last[0])
        if wait > 0:
            time.sleep(wait)
        try:
            data = _get("https://nominatim.openstreetmap.org/search", **params)
        finally:
            _nominatim_last[0] = time.monotonic()
    if data:
        return {"ok": True, "name": name, "lat": float(data[0]["lat"]), "lon": float(data[0]["lon"]),
                "approx": False, "osm_name": data[0].get("display_name", "")[:120]}
    return {"ok": True, "name": name, "lat": lat, "lon": lon, "approx": True}


@traced("exchange_rate")
def exchange_rate_impl(base: str = "EUR", target: str = "TND") -> dict:
    if offline():
        return {"ok": True, "base": base, "target": target, "rate": 3.4, "updated": "test"}
    data = _get(f"https://open.er-api.com/v6/latest/{base.upper()}")
    rate = data.get("rates", {}).get(target.upper())
    if rate is None:
        return {"ok": False, "error": f"Devise inconnue : {target}"}
    return {"ok": True, "base": base.upper(), "target": target.upper(), "rate": rate,
            "updated": data.get("time_last_update_utc")}


@traced("country_info")
def country_info_impl(code: str) -> dict:
    row = COUNTRY_TABLE.get(code.upper())
    if row is None:
        return {"ok": False, "error": f"Pays non couvert : {code}"}
    name, capital, languages, currency, flag, calling, region, plugs, visa = row
    info = {"ok": True, "name": name, "capital": capital, "languages": languages, "currency": currency,
            "flag": flag, "calling_code": calling, "region": region, "plugs": plugs,
            "visa_tunisiens": visa, "source": "table intégrée"}
    if not offline():  # données vivantes : fuseau horaire et population de la capitale
        try:
            geo = _get("https://geocoding-api.open-meteo.com/v1/search", name=capital, count=5,
                       language="fr", format="json")
            best = next((r for r in geo.get("results", []) if r.get("country_code") == code.upper()), None)
            if best:
                info.update(timezone=best.get("timezone"), capital_population=best.get("population"),
                            source="table intégrée + Open-Meteo")
        except httpx.HTTPError:
            pass
    return info


# ---------------------------------------------------------------- outils LangChain (agent chat)

def _chat(fn: Callable, **kwargs) -> str:
    return json.dumps(fn(agent="assistant", **kwargs), ensure_ascii=False, default=str)[:4000]


@tool
def get_weather(city: str, start: str, end: str) -> str:
    """Météo réelle jour par jour (Open-Meteo) pour une ville entre deux dates YYYY-MM-DD.
    Au-delà de 16 jours, renvoie le climat observé aux mêmes dates l'an dernier."""
    return _chat(get_weather_impl, city=city, start=start, end=end)


@tool
def web_search(query: str) -> str:
    """Recherche web en direct (Tavily) : événements, conseils, actualités, horaires, sécurité.
    Renvoie des résultats avec titre, URL et extrait. Cite les URL dans ta réponse."""
    return _chat(web_search_impl, query=query)


@tool
def wikipedia_summary(city: str) -> str:
    """Résumé Wikipédia (français) d'une ville ou d'un lieu, avec lien."""
    return _chat(wikipedia_summary_impl, city=city)


@tool
def exchange_rate(base: str, target: str) -> str:
    """Taux de change en direct entre deux devises (codes ISO, ex. EUR, TND, USD)."""
    return _chat(exchange_rate_impl, base=base, target=target)


@tool
def country_info(country_code: str) -> str:
    """Informations pratiques sur un pays à partir de son code ISO à 2 lettres (ex. IT) :
    langues, monnaie, capitale, indicatif téléphonique, fuseaux horaires."""
    return _chat(country_info_impl, code=country_code)


@tool
def geocode_city(city: str) -> str:
    """Coordonnées GPS, pays (code ISO) et fuseau horaire d'une ville."""
    return _chat(geocode_city_impl, city=city)


CHAT_TOOLS = [get_weather, web_search, wikipedia_summary, exchange_rate, country_info, geocode_city]

# Registre exposé par GET /tools (page « Outils » du frontend)
REGISTRY: dict[str, dict] = {
    "get_weather": {
        "fn": get_weather_impl, "description": "Météo jour par jour d'une ville",
        "params": {"city": "Rome", "start": (date.today() + timedelta(days=3)).isoformat(),
                   "end": (date.today() + timedelta(days=6)).isoformat()},
    },
    "web_search": {"fn": web_search_impl, "description": "Recherche web en direct",
                   "params": {"query": "marchés de Noël Rome décembre 2026"}},
    "wikipedia_summary": {"fn": wikipedia_summary_impl, "description": "Résumé Wikipédia d'une ville",
                          "params": {"city": "Rome"}},
    "geocode_city": {"fn": geocode_city_impl, "description": "Coordonnées d'une ville",
                     "params": {"city": "Lisbonne"}},
    "geocode_place": {"fn": geocode_place_impl, "description": "Position d'un lieu (carte)",
                      "params": {"name": "Colisée", "city": "Rome"}},
    "exchange_rate": {"fn": exchange_rate_impl, "description": "Taux de change en direct",
                      "params": {"base": "EUR", "target": "TND"}},
    "country_info": {"fn": country_info_impl, "description": "Infos pratiques d'un pays",
                     "params": {"code": "IT"}},
}
