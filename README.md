# MultiAgent Travel Planner

Application web où **six agents d'intelligence artificielle** préparent un voyage au départ de Tunis : vols aller-retour, hôtel et programme jour par jour, dans le budget du voyageur. On voit les agents travailler **en direct** : leurs raisonnements, les outils qu'ils appellent (des API réelles et gratuites) et les messages qu'ils s'envoient.

Projet Scrum ISAMM (Méthodes Agiles, 3 INLOG).

**Stack** : FastAPI, LangGraph, Groq (gpt-oss-120b), PostgreSQL · React (Vite), three.js, GSAP + Lenis, Leaflet, lucide-react · Docker Compose, CI GitHub Actions.

---

## Les agents

```
START ─┬─ Météo ────────┐                      (en parallèle)
       └─ Explorateur ──┴─> Planificateur ─> Programme <─> Budget ─> END
                                                  (boucle si trop cher)

Assistant : agent de chat qui choisit lui-même ses outils
```

| Agent | Rôle | Outils | Données |
|---|---|---|---|
| **Météo** | Prévisions des jours du séjour, signale les jours de pluie | `get_weather` | Open-Meteo, **réel** |
| **Explorateur** | Résumé de la ville, conseils du mois avec leurs sources, infos pays, taux EUR → TND | `web_search`, `wikipedia_summary`, `country_info`, `exchange_rate` | Tavily, Wikipédia, open.er-api.com, **réel** |
| **Planificateur** | Choisit les vols et l'hôtel avec le LLM | `search_flights`, `search_hotels` + LLM Groq | catalogue **simulé** |
| **Programme** | 2 à 4 activités par jour, en intérieur les jours de pluie, carte | `search_activities`, `geocode_place` | catalogue **simulé**, Nominatim (OpenStreetMap) **réel** |
| **Budget** | Vérifie le coût total, remplace ce qui est trop cher, donne le total en dinars | taux de l'explorateur | — |
| **Assistant** | Répond aux questions sur le voyage et affiche son raisonnement | tous les outils réels + catalogue | Groq (appel d'outils) |

Les agents ne se parlent qu'à travers l'état partagé du graphe LangGraph. Chaque étape est publiée sur un bus d'événements (`backend/app/agents/events.py`) puis envoyée au navigateur en flux SSE.

> **Réel ou simulé** : la météo, la recherche web, le taux de change et la carte sont réels. Les vols, hôtels et activités sont simulés : 12 villes, de décembre 2026 à janvier 2027. Les infos pays viennent d'une table intégrée, complétée par Open-Meteo, car REST Countries exige désormais une clé.

---

## Ce qu'on voit dans l'application

1. **Accueil** : un récit au scroll autour d'une Terre en 3D. À la fin, on choisit une ville sur le globe.
2. **Inscription / connexion** (JWT).
3. **Nouveau voyage** : destination, dates, voyageurs, budget.
4. **Agents en direct** :
   - le graphe animé : l'agent actif tourne, et un point voyage sur la flèche quand un agent envoie un message à un autre ;
   - le fil chronologique : pensées, appels d'outils (entrées, réponse, durée, badge « API réelle » ou « catalogue simulé ») et messages entre agents.
5. **Page voyage**, avec un panneau gauche (budget + journal des agents) et trois onglets :
   - **Programme** : vols, hôtel, jours avec la météo réelle ; les jours de pluie, les activités sont en intérieur ;
   - **Agents** : la trace complète de la dernière exécution, avec un bouton « Rejouer » ;
   - **Destination** : résumé de la ville, conseils web avec leurs sources, fiche pays, budget en dinars, carte OpenStreetMap.
6. **« Demander aux agents »** (bouton en bas à droite) : le chat de l'agent assistant. On voit chaque outil qu'il appelle.
7. **Agents & outils** (`/agents`) : les 6 agents, et chaque outil réel avec un bouton « Tester en direct ».
8. **Mes voyages** : l'historique de l'utilisateur connecté ; l'icône corbeille supprime un voyage et ses itinéraires.

**Scénario de démo** : Rome, du 14 au 18 décembre 2026, 2 voyageurs, 1 500 €. Ensuite :
- ouvrir l'onglet Agents puis Destination ;
- demander au chat « Quel temps le 15 et combien en dinars ? » ;
- refaire avec un budget de 300 € : l'agent budget explique l'écart.

---

## Lancer le projet

### 1. Les clés (gratuites)

```bash
cp .env.example .env        # Windows PowerShell : copy .env.example .env
```

Dans `.env` :

| Variable | Où l'obtenir | Sans la clé |
|---|---|---|
| `GROQ_API_KEY` | https://console.groq.com | les agents choisissent la combinaison la moins chère des données simulées ; le chat est indisponible |
| `TAVILY_API_KEY` | https://app.tavily.com (1 000 recherches/mois) | la recherche web se rabat sur Wikipédia, qui peut être bloqué sur certains réseaux |

`.env` n'est jamais commité : chacun met ses propres clés.

### 2a. Avec Docker

```bash
docker compose up --build
```

### 2b. Sans Docker (SQLite, plus rapide pour développer)

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000      # lit le .env tout seul
```

```bash
cd frontend
npm install
npm run dev
```

- Application : http://localhost:5173
- API et documentation Swagger : http://localhost:8000/docs

### Après un `git pull`

De nouvelles dépendances frontend ont été ajoutées : `leaflet` pour la carte, `lucide-react` pour les icônes.
- **Sans Docker** : `cd frontend && npm install`.
- **Avec Docker** : `docker compose up --build --renew-anon-volumes`. Sans cette option, le conteneur garde les anciens `node_modules` et la page ne se charge pas.
- Après avoir modifié `.env`, **redémarrez l'API** : la clé n'est lue qu'au démarrage.

---

## API (principales routes)

| Route | Rôle |
|---|---|
| `POST /auth/register`, `POST /auth/login` | compte et jeton JWT |
| `POST /trips`, `GET /trips`, `GET /trips/{id}` | demandes de voyage |
| `DELETE /trips/{id}` | supprime un voyage et ses itinéraires (`204`) |
| `POST /itineraries/generate` | lance les agents (réponse unique) |
| `POST /itineraries/generate/stream` | lance les agents **en direct** (SSE : `agent_start`, `thought`, `tool_call`, `tool_result`, `handoff`, `agent_end`, `done`) |
| `GET /trips/{id}/itinerary` | dernier itinéraire, avec la trace des agents |
| `POST /trips/{id}/chat` | agent assistant, en direct (SSE) |
| `GET /tools`, `POST /tools/{name}/run` | liste des outils réels, test d'un outil |
| `GET /health` | état de l'API et de la base (`503` si la base ne répond pas) |

Le contrat complet est dans `openapi.yaml` (OpenAPI 3.1). Le test `tests/test_openapi_contract.py` échoue si une route du code n'y est pas documentée. La documentation interactive générée par FastAPI reste disponible sur http://localhost:8000/docs.

L'historique des versions est dans [CHANGELOG.md](CHANGELOG.md).

---

## Tests

```bash
cd backend && python -m pytest -q     # 110 tests ; ou : docker compose exec backend python -m pytest -q
cd frontend && npm test
```

Les tests n'appellent jamais Internet : `OFFLINE_TOOLS=1` (réglé dans `backend/tests/conftest.py`) remplace les API réelles par des réponses fixes. `tests/test_agents_live.py` vérifie :
- le flux en direct ;
- les agents en parallèle ;
- les activités en intérieur les jours de pluie ;
- le catalogue d'outils.

La date du jour est fixée au 1er décembre 2026 pendant les tests (`backend/tests/conftest.py`) : le catalogue simulé couvre décembre 2026 - janvier 2027, la suite reste donc verte quel que soit le jour où elle tourne.

La CI GitHub Actions lance à chaque pull request : le lint et les tests backend, les tests et le build frontend, et le build Docker.

---

## Structure

```
backend/app/
  agents/
    graph.py            orchestrateur LangGraph (6 agents)
    weather_agent.py    agent météo
    research_agent.py   agent explorateur
    planner.py          agent planificateur (LLM Groq)
    activities.py       agent programme
    budget.py           agent budget
    chat_agent.py       agent assistant (boucle d'appels d'outils)
    real_tools.py       outils réels : Open-Meteo, Tavily, Nominatim, taux de change…
    tools.py            outils du catalogue simulé
    events.py           bus d'événements (pensées, outils, messages)
  routers/              auth, trips, itineraries (+ flux SSE), assistant (chat, outils)
  mock_data/            vols, hôtels, activités simulés
frontend/src/
  agents/               graphe animé, fil chronologique, rejouer
  chat/                 tiroir de l'agent assistant
  destination/          infos destination, carte Leaflet
  itinerary/            programme, budget, journal des agents
  pages/                pages (dont ToolsPage « Agents & outils »)
  landing/              page d'accueil avec le globe 3D
contracts/  openapi.yaml  PRODUCT.md (contexte produit pour le design)
```

---

## Équipe

Ines Cherif (Product Owner) · Khairi Hammami (Scrum Master) · Chaima, Ryned, Mahdi, Ranim (développeurs). Encadrante : Mme Wala Rebhi.

Travail en sprints de 2 semaines suivis dans Jira. Une branche et une pull request relue par ticket, aucun commit direct sur `main`.
