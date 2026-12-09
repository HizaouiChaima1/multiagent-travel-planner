import { CloudSun, Coins, Landmark, LocateFixed, MapPin, Play, Search, BookOpen } from "lucide-react";
import { useEffect, useState } from "react";
import AgentBadge from "../agents/AgentBadge.jsx";
import { fetchTools, runTool } from "../api/assistant.js";
import { AGENTS } from "../agents/agentMeta.js";

const TOOL_ICON = {
  get_weather: CloudSun,
  web_search: Search,
  wikipedia_summary: BookOpen,
  geocode_city: LocateFixed,
  geocode_place: MapPin,
  exchange_rate: Coins,
  country_info: Landmark,
};
import "../agents/agents.css";
import "./ToolsPage.css";

function ToolCard({ tool }) {
  const [params, setParams] = useState(JSON.stringify(tool.example, null, 1));
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run = async () => {
    setBusy(true);
    setError("");
    try {
      setResult(await runTool(tool.name, JSON.parse(params)));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  const status = tool.needs_key ? (tool.key_configured ? "ok" : "warn") : "ok";
  const Icon = TOOL_ICON[tool.name] ?? Search;
  return (
    <article className="tool-tile">
      <header>
        <span className="tool-tile-icon" aria-hidden="true">
          <Icon size={18} />
        </span>
        <code className="tool-name">{tool.name}</code>
        <span className={`key-dot ${status}`}>
          {tool.needs_key ? (tool.key_configured ? "clé configurée" : "sans clé : repli") : "sans clé"}
        </span>
      </header>
      <p className="tool-desc">{tool.description}</p>
      <p className="tool-api">
        {tool.api} · <span>{tool.host}</span>
      </p>
      <p className="tool-users">
        Utilisé par{" "}
        {tool.used_by.map((a) => (
          <AgentBadge key={a} id={a} size="sm" />
        ))}
      </p>
      <label className="tool-params">
        Paramètres (JSON)
        <textarea
          value={params}
          onChange={(e) => setParams(e.target.value)}
          rows={Math.max(3, params.split(/\n/).length)}
          spellCheck={false}
        />
      </label>
      <button type="button" className="secondary tool-run" onClick={run} disabled={busy}>
        <Play size={15} aria-hidden="true" /> {busy ? "Appel en cours…" : "Tester en direct"}
      </button>
      {error && <p className="error">{error}</p>}
      {result && (
        <pre className="tool-result">
          {`// ${result.ms} ms\n`}
          {JSON.stringify(result.result, null, 2)}
        </pre>
      )}
    </article>
  );
}

/** Page « Agents & outils » : architecture, outils réels et test en direct. */
export default function ToolsPage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchTools().then(setData, (e) => setError(e.message));
  }, []);

  return (
    <main className="page tools-page">
      <h1>Agents et outils</h1>
      <p className="lead">
        Six agents LangGraph. Deux tournent en parallèle et appellent des API réelles, gratuites, en direct.
      </p>
      {data && (
        <p className="tools-status">
          <span className={`key-dot ${data.groq ? "ok" : "warn"}`}>LLM Groq {data.groq ? "connecté" : "absent"}</span>
          {data.offline && <span className="key-dot warn">mode hors ligne</span>}
        </p>
      )}
      <section className="agent-cards" aria-label="Les agents">
        {Object.entries(AGENTS)
          .filter(([id]) => id !== "orchestrateur")
          .map(([id, a]) => (
            <article key={id} className="agent-card" style={{ "--agent": a.color }}>
              <span className="agent-card-icon" aria-hidden="true">
                <a.Icon size={20} strokeWidth={2.25} />
              </span>
              <h2>{a.label}</h2>
              <p>{a.role}</p>
            </article>
          ))}
      </section>
      <h2 className="tools-title">Outils réels</h2>
      {error && <p className="error banner">{error}</p>}
      <section className="tool-grid">
        {data?.tools.map((tool) => <ToolCard key={tool.name} tool={tool} />)}
      </section>
    </main>
  );
}
