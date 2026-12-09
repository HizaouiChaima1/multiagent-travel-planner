# MultiAgent Travel Planner

Application web où trois agents d'intelligence artificielle préparent un voyage au départ de Tunis : vols aller-retour, hôtel et programme jour par jour, dans le budget du voyageur. Projet Scrum ISAMM (Méthodes Agiles, 3 INLOG). Les vols, hôtels et activités sont **simulés** (12 villes, décembre 2026 à janvier 2027).

## Ce que fait l'application

1. Page d'accueil en récit au scroll autour d'une Terre en 3D : le vol Tunis → Rome se dessine, le programme s'ouvre sur Rome, l'anneau du budget se remplit. À la fin, on fait tourner le globe et on choisit une ville pour voir les prix depuis Tunis.
2. Inscription et connexion (JWT).
3. Demande de voyage : destination, dates, voyageurs, budget.
4. Les agents travaillent, enchaînés par un orchestrateur LangGraph :
   - **planificateur** : vols et hôtel (LLM Groq, gpt-oss-120b) ;
   - **programme** : 2 à 4 activités par jour, sans chevauchement ;
   - **budget** : vérifie le coût total, remplace ce qui est trop cher ou explique l'écart.
5. Page itinéraire : vols, hôtel, programme jour par jour, coût comparé au budget, journal des agents.
6. « Mes voyages » : historique de l'utilisateur connecté.

**Stack** : FastAPI, LangGraph, Groq, PostgreSQL · React (Vite), three.js, GSAP + Lenis · Docker Compose, CI GitHub Actions.

## Lancer le projet

Prérequis : Docker Desktop.

```bash
cp .env.example .env        # Windows PowerShell : copy .env.example .env
docker compose up --build
```

- Application : http://localhost:5173
- API et documentation : http://localhost:8000/docs

Renseigner `GROQ_API_KEY` dans `.env` (clé gratuite sur console.groq.com). **Sans clé**, ou si l'IA ne répond pas, les agents se rabattent automatiquement sur les données simulées (combinaison la moins chère) ; `PLANNER_MOCK=1` force ce mode.

**Important après un `git pull`** : si de nouvelles dépendances frontend ont été ajoutées (par exemple `gsap` et `lenis` pour la page d'accueil), relancer avec :

```bash
docker compose up --build --renew-anon-volumes
```

Sans cette option, le conteneur garde les anciens `node_modules` et la page ne se charge pas.

Scénario de démo : Rome, du 12 au 16 décembre 2026, 2 voyageurs, 1 500 € (dans le budget), puis 300 € (budget impossible, message de l'agent budget).

## Tests

```bash
cd backend && python -m pytest -q     # ou : docker compose exec backend python -m pytest -q
cd frontend && npm test
```

## Structure

```
backend/    API FastAPI : auth, voyages, agents (app/agents), données simulées
frontend/   React : pages, globe (src/landing), itinéraire (src/itinerary)
contracts/  exemples JSON du contrat d'API
openapi.yaml
```

## Équipe

Inès Cherif (Product Owner) · Khairi Hammami (Scrum Master) · Chaima, Ryned, Mahdi, Ranim (développeurs). Encadrante : Mme Wala Rebhi.

Travail en sprints de 2 semaines suivis dans Jira. Une branche et une pull request relue par ticket, aucun commit direct sur `main`.

## Agents visibles et outils réels (Sprint 2)

L'orchestrateur LangGraph enchaîne maintenant **6 agents**. Le frontend montre leur travail **en direct** (flux SSE `POST /itineraries/generate/stream`) :

```
START ─┬─ Météo ───────┐
       └─ Explorateur ─┴─> Planificateur (LLM Groq) -> Programme <-> Budget -> END
Assistant (chat) : agent ReAct qui choisit seul ses outils
```

| Agent | Outils | API |
|---|---|---|
| Météo | `get_weather` | Open-Meteo (prévisions, ou climat de l'an dernier si > 16 jours), sans clé |
| Explorateur | `web_search`, `wikipedia_summary`, `country_info`, `exchange_rate` | Tavily (clé gratuite), Wikipédia, Open-Meteo, open.er-api.com |
| Planificateur | `search_flights`, `search_hotels` + LLM Groq | catalogue simulé |
| Programme | `search_activities`, `geocode_place` | catalogue simulé, Nominatim (OpenStreetMap) |
| Budget | taux de change de l'explorateur | coût en € et en dinars |
| Assistant | tous les outils réels + catalogue | Groq tool-calling, raisonnement gpt-oss affiché |

Ce qu'on voit dans l'interface :
- **Pendant la génération** : le graphe animé (nœuds actifs, messages qui circulent entre les agents) et le fil des pensées et des appels d'outils (entrées, réponse, durée, badge « API réelle »).
- **Page voyage, onglets** :
  - *Programme* : la météo de chaque jour ; ☔ les jours de pluie, uniquement des activités en intérieur.
  - *Agents* : la trace enregistrée, rejouable.
  - *Destination* : le résumé, les conseils sourcés, les infos pays, le budget en TND et la carte.
- **Bouton « Demander aux agents »** : le chat de l'agent assistant.
- **Page « Agents & outils »** (`/agents`) : chaque outil peut être testé en direct.

Clé Tavily : créez-la gratuitement sur https://app.tavily.com, puis mettez `TAVILY_API_KEY=...` dans `.env`. Sans cette clé, la recherche web se rabat sur Wikipédia. En local hors Docker, le backend lit `.env` tout seul. En test, `OFFLINE_TOOLS=1` (réglé dans `conftest.py`) remplace les appels réseau par des réponses fixes.
