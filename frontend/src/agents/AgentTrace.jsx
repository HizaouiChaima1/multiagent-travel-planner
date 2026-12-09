import { ArrowRight, Brain, ChevronDown, CircleCheck, CircleX, Database, Globe, Play, Zap } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import AgentBadge from "./AgentBadge.jsx";
import { agentOf, formatMs } from "./agentMeta.js";

/** Regroupe chaque appel d'outil avec son résultat. */
function buildItems(events) {
  const items = [];
  for (const e of events) {
    if (e.type === "run_start") continue;
    if (e.type === "tool_result") {
      const call = [...items]
        .reverse()
        .find((i) => i.kind === "tool" && !i.result && i.call.agent === e.agent && i.call.tool === e.tool);
      if (call) {
        call.result = e;
        continue;
      }
      items.push({ kind: "tool", call: { ...e, args: null }, result: e });
      continue;
    }
    items.push(e.type === "tool_call" ? { kind: "tool", call: e, result: null } : { kind: e.type, event: e });
  }
  return items;
}

function ToolCard({ call, result }) {
  const [open, setOpen] = useState(false);
  const real = call.host && call.host !== "local";
  const state = !result ? "running" : result.ok ? "ok" : "fail";
  return (
    <div className="tool-card" data-state={state}>
      <div className="tool-head">
        <span className="tool-kind" aria-hidden="true">
          {real ? <Globe size={14} /> : <Database size={14} />}
        </span>
        <code className="tool-name">{call.tool}</code>
        <span className={real ? "tool-badge real" : "tool-badge mock"}>
          {real ? call.host : "catalogue simulé"}
        </span>
        <span className="tool-time">
          {state === "running" && <span className="tool-pending">appel en cours</span>}
          {state === "ok" && <CircleCheck size={14} aria-label="réussi" />}
          {state === "fail" && <CircleX size={14} aria-label="échec" />}
          {result && formatMs(result.ms)}
        </span>
      </div>
      {call.args && <pre className="tool-args">{JSON.stringify(call.args)}</pre>}
      {result && (
        <button
          type="button"
          className="tool-toggle"
          aria-expanded={open}
          onClick={() => setOpen((o) => !o)}
        >
          <ChevronDown size={14} className="tool-chevron" aria-hidden="true" />
          {open ? "Masquer la réponse" : "Voir la réponse de l'outil"}
        </button>
      )}
      {open && result && <pre className="tool-result">{result.preview}</pre>}
    </div>
  );
}

function Entry({ item }) {
  const e = item.event ?? item.call;
  switch (item.kind) {
    case "agent_start":
      return (
        <p className="entry-line entry-start">
          <Play size={13} aria-hidden="true" /> {e.task}
        </p>
      );
    case "agent_end":
      return (
        <p className="entry-line entry-end">
          <CircleCheck size={14} aria-hidden="true" />
          <span>
            Terminé en {formatMs(e.ms)}. {e.summary}
          </span>
        </p>
      );
    case "thought":
      return (
        <p className="entry-thought">
          <Brain size={14} className="entry-glyph" aria-hidden="true" />
          <span>{e.text}</span>
        </p>
      );
    case "llm_call":
      return (
        <p className="entry-line entry-llm">
          <Zap size={13} aria-hidden="true" /> LLM {e.model} : {e.purpose}
        </p>
      );
    case "handoff":
      return (
        <div className="entry-handoff">
          <span className="entry-handoff-to">
            <ArrowRight size={14} aria-hidden="true" /> message pour <AgentBadge id={e.to} size="sm" />
          </span>
          <p>{e.message}</p>
        </div>
      );
    case "tool":
      return <ToolCard call={item.call} result={item.result} />;
    case "error":
      return <p className="error">{e.message}</p>;
    default:
      return null;
  }
}

/**
 * Fil d'activité des agents : chaîne de pensée, appels d'outils (entrées / sorties / durée),
 * messages transmis entre agents. Les lignes s'entrelacent quand deux agents tournent en parallèle.
 */
export default function AgentTrace({ events, follow = false }) {
  const items = useMemo(() => buildItems(events), [events]);
  const [filter, setFilter] = useState(null);
  const list = useRef(null);
  const agents = [...new Set(events.map((e) => e.agent))].filter((a) => a !== "orchestrateur");

  useEffect(() => {
    if (follow && list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [items.length, follow]);

  const shown = filter ? items.filter((i) => (i.event ?? i.call).agent === filter) : items;
  const tools = items.filter((i) => i.kind === "tool");
  const real = tools.filter((i) => i.call.host && i.call.host !== "local").length;
  const stats = [
    [items.filter((i) => i.kind === "thought").length, "pensées"],
    [tools.length, "appels d'outils"],
    [real, "vers des API réelles"],
    [items.filter((i) => i.kind === "handoff").length, "messages entre agents"],
  ];

  return (
    <section className="agent-trace" aria-label="Activité des agents">
      <dl className="trace-stats">
        {stats.map(([value, label]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
      <div className="trace-filter" role="group" aria-label="Filtrer par agent">
        <button type="button" aria-pressed={!filter} onClick={() => setFilter(null)}>
          Tous les agents
        </button>
        {agents.map((a) => (
          <button
            key={a}
            type="button"
            aria-pressed={filter === a}
            style={{ "--agent": agentOf(a).color }}
            onClick={() => setFilter(filter === a ? null : a)}
          >
            {agentOf(a).label}
          </button>
        ))}
      </div>
      <ol className="trace-list" ref={list}>
        {shown.map((item, index) => {
          const e = item.event ?? item.call;
          const prev = shown[index - 1];
          const sameAgent = prev && (prev.event ?? prev.call).agent === e.agent;
          const { Icon, color } = agentOf(e.agent);
          return (
            <li
              key={index}
              className="trace-row"
              data-kind={item.kind}
              data-continued={sameAgent || undefined}
              style={{ "--agent": color }}
            >
              <span className="trace-time">{(e.t_ms / 1000).toFixed(1).replace(".", ",")} s</span>
              <span className="trace-node" aria-hidden="true">
                {!sameAgent && <Icon size={14} strokeWidth={2.25} />}
              </span>
              <div className="trace-content">
                {!sameAgent && <span className="trace-agent">{agentOf(e.agent).label}</span>}
                <Entry item={item} />
              </div>
            </li>
          );
        })}
        {!shown.length && <li className="trace-empty">En attente du premier agent…</li>}
      </ol>
    </section>
  );
}
