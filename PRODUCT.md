# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
A student Scrum team's travel planner, evaluated by their professor in a live, projected or screen-shared class demo. The prof must see at a glance that real agents are working: which agent is acting, what it thinks, which real tool it calls, what it hands to the next agent. Secondary: a Tunisian traveller planning a short trip from Tunis.

## Product Purpose
Plan a trip from Tunis (flights, hotel, day-by-day activities) within a budget, using a LangGraph multi-agent system. Success in the demo: every agent capability is visible and legible in the front end.

## Positioning
Six cooperating agents (météo, explorateur, planificateur, programme, budget, assistant) that call real free APIs (Open-Meteo, Tavily, Nominatim/OpenStreetMap, open.er-api) and stream their reasoning, tool calls and handoffs live to the UI.

## Operating Context
French-language UI. Demo scenario: Rome, 14–18 Dec 2026, 2 travellers, 1500 €. Screens: landing (3D globe), login/signup, planner form, my trips, itinerary (Programme / Agents / Destination tabs), live agent run, assistant chat drawer, Agents & outils page.

## Capabilities and Constraints
- Flights, hotels and activities come from a simulated catalogue (Dec 2026 – Jan 2027). The weather, web search, geocoding and exchange rate are real.
- Country info is a built-in table plus live Open-Meteo data, because REST Countries now needs a key.
- Stack: React 18 + Vite, plain CSS with tokens in `frontend/src/styles/tokens.css`. FastAPI backend.

## Brand Commitments
- Keep the existing identity: the colours (night #132238, lagoon #1b8a9a, saffron #f4b73f, mist #eef4f5), the fonts (Bricolage Grotesque display, Instrument Sans body) and the layout positions (dark side panel plus light content). Ines asked to enhance, not replace (2026-12-09).

## Evidence on Hand
Real agent traces are stored on each itinerary (`trace`). No testimonials, users or metrics exist; never invent them.

## Product Principles
- Show the work: every agent action must be visible, attributed and timed.
- Real versus simulated is always labelled honestly.
- Legible from the back of a classroom: strong hierarchy, generous size, no fiddly detail.
