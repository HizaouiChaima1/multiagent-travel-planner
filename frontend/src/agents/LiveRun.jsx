import AgentGraph from "./AgentGraph.jsx";
import AgentTrace from "./AgentTrace.jsx";
import { summarize } from "./agentMeta.js";
import "./agents.css";

const TOTAL_AGENTS = 5;

/** Écran pendant que les agents travaillent : graphe animé + fil d'activité en direct. */
export default function LiveRun({ destination, events }) {
  const state = summarize(events);
  const done = Object.entries(state).filter(([id, s]) => id !== "orchestrateur" && s.status === "done").length;
  const elapsed = events.length ? events[events.length - 1].t_ms ?? 0 : 0;
  return (
    <section className="live-run" aria-live="polite">
      <header className="live-head">
        <div>
          <h1>Les agents préparent {destination}</h1>
          <p className="live-sub">
            LangGraph orchestre cinq agents : deux enquêtent en parallèle avec des API réelles, puis le LLM
            Groq choisit vols et hôtel.
          </p>
        </div>
        <div className="live-status" role="status">
          <span className="live-pill">
            <span className="live-dot" aria-hidden="true" /> En direct
          </span>
          <span className="live-count">
            {Math.min(done, TOTAL_AGENTS)}/{TOTAL_AGENTS} agents · {(elapsed / 1000).toFixed(1).replace(".", ",")} s
          </span>
        </div>
      </header>
      <AgentGraph events={events} running />
      <AgentTrace events={events} follow />
    </section>
  );
}
