// Les agents du système : rôle, couleur, icône et position dans le graphe.
import {
  CloudSun,
  Compass,
  Network,
  PlaneTakeoff,
  Sparkles,
  CalendarRange,
  WalletCards,
} from "lucide-react";

export const AGENTS = {
  meteo: {
    label: "Météo",
    Icon: CloudSun,
    color: "#3a7bd5",
    role: "Prévisions réelles des jours du séjour",
    tools: ["get_weather"],
  },
  explorateur: {
    label: "Explorateur",
    Icon: Compass,
    color: "#7b5cd6",
    role: "Recherche web, Wikipédia, pays, devise",
    tools: ["web_search", "wikipedia_summary", "country_info", "exchange_rate"],
  },
  planificateur: {
    label: "Planificateur",
    Icon: PlaneTakeoff,
    color: "#c98410",
    role: "LLM Groq : choisit vols et hôtel",
    tools: ["search_flights", "search_hotels"],
  },
  programme: {
    label: "Programme",
    Icon: CalendarRange,
    color: "#1b8a9a",
    role: "Activités jour par jour, carte",
    tools: ["search_activities", "geocode_place"],
  },
  budget: {
    label: "Budget",
    Icon: WalletCards,
    color: "#2f9e6b",
    role: "Coût total, ajustements, dinars",
    tools: [],
  },
  assistant: {
    label: "Assistant",
    Icon: Sparkles,
    color: "#c2477a",
    role: "Chat : choisit seul ses outils",
    tools: [],
  },
  orchestrateur: { label: "Orchestrateur", Icon: Network, color: "#5b6878", role: "LangGraph" },
};

export const agentOf = (id) => AGENTS[id] ?? { label: id, Icon: Network, color: "#5b6878" };

/** Résume la trace : état de chaque agent (todo / active / done), durée, outils. */
export function summarize(events) {
  const state = {};
  for (const e of events) {
    const s = (state[e.agent] ??= { status: "todo", tools: 0, thoughts: 0 });
    if (e.type === "agent_start") s.status = "active";
    if (e.type === "agent_end") {
      s.status = "done";
      s.ms = e.ms;
      s.summary = e.summary;
    }
    if (e.type === "tool_call") s.tools += 1;
    if (e.type === "thought") s.thoughts += 1;
  }
  return state;
}

/** Durée lisible : 840 ms, 2,6 s. */
export function formatMs(ms = 0) {
  return ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1).replace(".", ",")} s`;
}
