import { agentOf, formatMs } from "../agents/agentMeta.js";
import { AGENT_LABEL } from "./labels.js";

/** Journal de l'orchestrateur (US08) : ce que chaque agent a fait, dans l'ordre. */
export default function AgentLog({ steps }) {
  if (!steps.length) return null;
  return (
    <section className="agent-log" aria-labelledby="agent-log-title">
      <h2 id="agent-log-title">Ce que les agents ont fait</h2>
      <ol>
        {steps.map((step, index) => {
          const { Icon, color } = agentOf(step.agent);
          return (
            <li key={index} style={{ "--agent": color }}>
              <span className="agent-log-icon" aria-hidden="true">
                <Icon size={14} strokeWidth={2.25} />
              </span>
              <div>
                <p className="agent-name">
                  {AGENT_LABEL[step.agent] ?? step.agent}
                  <span className="agent-log-ms">{formatMs(step.duration_ms)}</span>
                </p>
                <p className="agent-log-msg">{step.message}</p>
              </div>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
