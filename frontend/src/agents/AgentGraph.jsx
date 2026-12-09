import { ArrowRight } from "lucide-react";
import { agentOf, formatMs, summarize } from "./agentMeta.js";

// Disposition du graphe LangGraph (coordonnées du centre de chaque nœud).
const NODES = {
  start: { x: 40, y: 150 },
  meteo: { x: 215, y: 62 },
  explorateur: { x: 215, y: 238 },
  planificateur: { x: 420, y: 150 },
  programme: { x: 615, y: 150 },
  budget: { x: 805, y: 150 },
};
const W = 150;
const H = 58;

// Arêtes du graphe d'exécution (traits pleins).
const FLOW = [
  ["start", "meteo"],
  ["start", "explorateur"],
  ["meteo", "planificateur"],
  ["explorateur", "planificateur"],
  ["planificateur", "programme"],
  ["programme", "budget"],
];
// Messages entre agents qui ne suivent pas une arête du graphe (pointillés).
const MESSAGES = [
  ["meteo", "programme"],
  ["explorateur", "budget"],
];

function edgePath(a, b, kind) {
  const p = NODES[a];
  const q = NODES[b];
  const x1 = a === "start" ? p.x + 10 : p.x + W / 2;
  const x2 = q.x - W / 2;
  if (kind === "loop") {
    // budget -> programme : arc par-dessus
    return `M ${p.x - 30} ${p.y - H / 2} C ${p.x - 40} ${p.y - 110}, ${q.x + 40} ${q.y - 110}, ${q.x + 30} ${q.y - H / 2}`;
  }
  if (kind === "message") {
    const up = p.y < 150;
    const yMid = up ? 18 : 290;
    return `M ${p.x + W / 2} ${p.y} C ${p.x + 220} ${yMid}, ${q.x - 60} ${yMid}, ${q.x} ${q.y + (up ? -H / 2 : H / 2)}`;
  }
  const mx = (x1 + x2) / 2;
  return `M ${x1} ${p.y} C ${mx} ${p.y}, ${mx} ${q.y}, ${x2} ${q.y}`;
}

/**
 * Graphe des agents : nœuds animés pendant l'exécution, arêtes qui s'allument quand un agent
 * transmet un message à un autre (handoff). `events` = trace en direct ou rejouée.
 */
export default function AgentGraph({ events, running = false }) {
  const state = summarize(events);
  const handoffs = events.filter((e) => e.type === "handoff");
  const lastHandoff = handoffs[handoffs.length - 1];
  const fired = new Set(handoffs.map((h) => `${h.agent}-${h.to}`));
  const loopFired = fired.has("budget-programme");
  const started = events.some((e) => e.type === "agent_start");

  const edgeState = (a, b) => {
    if (a === "start") return started ? "done" : "todo";
    const s = state[a]?.status;
    if (lastHandoff && lastHandoff.agent === a && lastHandoff.to === b && running) return "active";
    if (fired.has(`${a}-${b}`) || (s === "done" && state[b])) return "done";
    return "todo";
  };

  return (
    <figure className="agent-graph">
      <svg viewBox="0 0 900 300" role="img" aria-label="Graphe des agents LangGraph">
        <defs>
          <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill="currentColor" />
          </marker>
        </defs>

        {FLOW.map(([a, b]) => (
          <path
            key={`${a}-${b}`}
            id={`edge-${a}-${b}`}
            d={edgePath(a, b)}
            className="edge"
            data-state={edgeState(a, b)}
            markerEnd="url(#arrow)"
          />
        ))}
        <path
          id="edge-budget-programme"
          d={edgePath("budget", "programme", "loop")}
          className="edge edge-loop"
          data-state={loopFired ? (running && lastHandoff?.agent === "budget" ? "active" : "done") : "todo"}
          markerEnd="url(#arrow)"
        />
        <text x="710" y="58" className="edge-label">boucle si trop cher</text>
        {MESSAGES.map(([a, b]) => (
          <path
            key={`${a}-${b}`}
            id={`edge-${a}-${b}`}
            d={edgePath(a, b, "message")}
            className="edge edge-message"
            data-state={edgeState(a, b)}
            markerEnd="url(#arrow)"
          />
        ))}

        {/* Paquet qui voyage sur l'arête du dernier message transmis */}
        {running && lastHandoff && (
          <circle key={`${lastHandoff.agent}-${lastHandoff.to}-${handoffs.length}`} r="6" className="packet">
            <animateMotion dur="0.9s" repeatCount="indefinite">
              <mpath href={`#edge-${lastHandoff.agent}-${lastHandoff.to}`} />
            </animateMotion>
          </circle>
        )}

        <g className="node-start">
          <circle cx={NODES.start.x} cy={NODES.start.y} r="12" />
          <text x={NODES.start.x} y={NODES.start.y + 32} textAnchor="middle">START</text>
        </g>

        {Object.entries(NODES)
          .filter(([id]) => id !== "start")
          .map(([id, { x, y }]) => {
            const meta = agentOf(id);
            const s = state[id] ?? { status: "todo" };
            const { Icon } = meta;
            return (
              <g key={id} className="node" data-state={s.status} style={{ "--agent": meta.color }}>
                <rect x={x - W / 2} y={y - H / 2} width={W} height={H} rx="14" />
                <circle cx={x - W / 2 + 26} cy={y} r="15" className="node-disc" />
                <Icon x={x - W / 2 + 17} y={y - 9} size={18} strokeWidth={2.25} className="node-icon" />
                {s.status === "active" && (
                  <circle cx={x - W / 2 + 26} cy={y} r="19" className="node-spinner" />
                )}
                <text x={x - W / 2 + 50} y={y - 3} className="node-label">{meta.label}</text>
                <text x={x - W / 2 + 50} y={y + 15} className="node-sub">
                  {s.status === "done"
                    ? `${formatMs(s.ms)} · ${s.tools} outil${s.tools > 1 ? "s" : ""}`
                    : s.status === "active"
                      ? "travaille…"
                      : "en attente"}
                </text>
              </g>
            );
          })}
        <text x="215" y="296" textAnchor="middle" className="edge-label">en parallèle</text>
      </svg>
      {lastHandoff && (
        <figcaption className="handoff-banner">
          <span className="handoff-route">
            <span style={{ color: agentOf(lastHandoff.agent).color }}>{agentOf(lastHandoff.agent).label}</span>
            <ArrowRight size={14} aria-hidden="true" />
            <span style={{ color: agentOf(lastHandoff.to).color }}>{agentOf(lastHandoff.to).label}</span>
          </span>
          <span className="handoff-text">{lastHandoff.message}</span>
        </figcaption>
      )}
    </figure>
  );
}
