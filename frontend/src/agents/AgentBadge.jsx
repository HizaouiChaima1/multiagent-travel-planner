import { agentOf } from "./agentMeta.js";

/** Pastille d'agent : icône dans un disque à la couleur de l'agent, nom optionnel. */
export default function AgentBadge({ id, withLabel = true, size = "md" }) {
  const { Icon, label, color } = agentOf(id);
  return (
    <span className={`agent-badge agent-badge-${size}`} style={{ "--agent": color }}>
      <span className="agent-badge-icon" aria-hidden="true">
        <Icon size={size === "sm" ? 12 : 14} strokeWidth={2.25} />
      </span>
      {withLabel && <span className="agent-badge-label">{label}</span>}
    </span>
  );
}
