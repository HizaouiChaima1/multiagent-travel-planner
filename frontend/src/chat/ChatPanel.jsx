import { Brain, ChevronDown, CircleCheck, CircleX, Globe, Database, SendHorizontal, Sparkles, X, Zap } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { askAssistant } from "../api/assistant.js";
import { agentOf } from "../agents/agentMeta.js";
import "./chat.css";

/** Markdown minimal (gras, listes, liens) après échappement du HTML. */
function renderMarkdown(text) {
  const esc = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return esc
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank" rel="noreferrer">$1 ↗</a>')
    .replace(/(^|[\s(])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noreferrer">$2</a>')
    .replace(/^\s*[-*] (.+)$/gm, "• $1")
    .replace(/\n/g, "<br>");
}

function Steps({ events, pending }) {
  const [open, setOpen] = useState(true);
  const tools = events.filter((e) => e.type === "tool_call");
  const thoughts = events.filter((e) => e.type === "thought");
  if (!events.length) return null;
  return (
    <div className="chat-steps">
      <button type="button" aria-expanded={open} onClick={() => setOpen((o) => !o)}>
        <ChevronDown size={15} className="chat-chevron" aria-hidden="true" />
        Raisonnement : {thoughts.length} pensée{thoughts.length > 1 ? "s" : ""}, {tools.length} outil
        {tools.length > 1 ? "s" : ""}
        {pending && <span className="chat-working">en cours</span>}
      </button>
      {open && (
        <ol>
          {events
            .filter((e) => ["thought", "tool_call", "tool_result", "llm_call"].includes(e.type))
            .map((e, i) => (
              <li key={i} className={`chat-step chat-${e.type}`}>
                {e.type === "thought" && (
                  <p>
                    <Brain size={13} aria-hidden="true" /> <span>{e.text}</span>
                  </p>
                )}
                {e.type === "llm_call" && (
                  <p className="chat-llm">
                    <Zap size={13} aria-hidden="true" /> <span>{e.purpose}</span>
                  </p>
                )}
                {e.type === "tool_call" && (
                  <p>
                    {e.host !== "local" ? <Globe size={13} aria-hidden="true" /> : <Database size={13} aria-hidden="true" />}
                    <span>
                      <code>{e.tool}</code>
                      {e.args ? ` ${JSON.stringify(e.args)}` : ""}{" "}
                      <span className="chat-host">{e.host !== "local" ? e.host : "catalogue simulé"}</span>
                    </span>
                  </p>
                )}
                {e.type === "tool_result" && (
                  <p className={e.ok ? "chat-result" : "chat-result fail"}>
                    {e.ok ? <CircleCheck size={13} aria-hidden="true" /> : <CircleX size={13} aria-hidden="true" />}
                    <span>
                      {e.tool} · {e.ms} ms
                    </span>
                  </p>
                )}
              </li>
            ))}
        </ol>
      )}
    </div>
  );
}

/** Tiroir « Demander aux agents » : l'agent assistant choisit seul ses outils (ReAct). */
export default function ChatPanel({ trip, open, onClose }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  const meta = agentOf("assistant");
  const suggestions = [
    `Quel temps fera-t-il à ${trip.destination} pendant mon séjour ?`,
    `Quels événements à ${trip.destination} en ${new Date(trip.departure_date).toLocaleDateString("fr-FR", { month: "long" })} ?`,
    "Combien fait mon budget en dinars tunisiens ?",
    "Que faire s'il pleut ? Propose des activités en intérieur.",
  ];

  useEffect(() => {
    end.current?.scrollIntoView({ block: "nearest" });
  }, [messages]);

  const send = async (text) => {
    const question = text.trim();
    if (!question || busy) return;
    const history = [...messages.filter((m) => m.content), { role: "user", content: question }];
    setMessages([...history, { role: "assistant", content: "", events: [], pending: true }]);
    setInput("");
    setBusy(true);
    const patchLast = (fn) =>
      setMessages((list) => [...list.slice(0, -1), fn(list[list.length - 1])]);
    try {
      const last = await askAssistant(
        trip.id,
        history.map(({ role, content }) => ({ role, content })),
        (event) => patchLast((m) => ({ ...m, events: [...m.events, event] })),
      );
      patchLast((m) => ({
        ...m,
        pending: false,
        content: last?.type === "answer" ? last.text : "",
        error: last?.type === "error" ? last.message : null,
      }));
    } catch (e) {
      patchLast((m) => ({ ...m, pending: false, error: e.message }));
    } finally {
      setBusy(false);
    }
  };

  return (
    <aside className="chat-drawer" data-open={open} aria-hidden={!open} style={{ "--agent": meta.color }}>
      <header className="chat-head">
        <div>
          <p className="chat-title">
            <span className="chat-avatar" aria-hidden="true">
              <Sparkles size={16} />
            </span>
            Agent assistant
          </p>
          <p className="chat-sub">LLM Groq avec outils réels : météo, recherche web, devise, pays, catalogue.</p>
        </div>
        <button type="button" className="chat-close" onClick={onClose} aria-label="Fermer l'assistant">
          <X size={18} />
        </button>
      </header>
      <div className="chat-body">
        {!messages.length && (
          <div className="chat-suggest">
            <p>Posez une question sur votre voyage. L'agent décide lui-même quels outils appeler.</p>
            {suggestions.map((s) => (
              <button key={s} type="button" onClick={() => send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className={`chat-msg chat-${m.role}`}>
            {m.role === "assistant" && <Steps events={m.events ?? []} pending={m.pending} />}
            {m.content && (
              <div className="chat-text" dangerouslySetInnerHTML={{ __html: renderMarkdown(m.content) }} />
            )}
            {m.pending && !m.content && (
              <p className="chat-typing">
                <span /> <span /> <span />
              </p>
            )}
            {m.error && <p className="error">{m.error}</p>}
          </div>
        ))}
        <div ref={end} />
      </div>
      <form
        className="chat-form"
        onSubmit={(e) => {
          e.preventDefault();
          send(input);
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ex. : y a-t-il des marchés de Noël ?"
          aria-label="Votre question"
          disabled={busy}
        />
        <button type="submit" className="chat-send" disabled={busy || !input.trim()} aria-label="Envoyer">
          <SendHorizontal size={18} />
        </button>
      </form>
    </aside>
  );
}
