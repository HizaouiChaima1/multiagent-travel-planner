import { RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import AgentGraph from "./AgentGraph.jsx";
import AgentTrace from "./AgentTrace.jsx";
import "./agents.css";

/** Onglet « Agents » : la trace enregistrée, rejouable au rythme réel (x2). */
export default function AgentReplay({ trace }) {
  const [count, setCount] = useState(trace.length);
  const timer = useRef(null);

  useEffect(() => () => clearTimeout(timer.current), []);

  const replay = () => {
    clearTimeout(timer.current);
    setCount(0);
    const step = (i) => {
      setCount(i);
      if (i >= trace.length) return;
      const gap = Math.min(Math.max((trace[i]?.t_ms ?? 0) - (trace[i - 1]?.t_ms ?? 0), 120), 1400) / 2;
      timer.current = setTimeout(() => step(i + 1), gap);
    };
    step(1);
  };

  if (!trace.length) {
    return <p className="lead">Cet itinéraire a été généré avant l'ajout de la trace : relancez les agents.</p>;
  }
  const events = trace.slice(0, count);
  return (
    <section className="agent-replay">
      <div className="replay-bar">
        <p>
          Dernière exécution enregistrée : <strong>{trace.length} événements</strong> en{" "}
          <strong>{((trace[trace.length - 1]?.t_ms ?? 0) / 1000).toFixed(1).replace(".", ",")} s</strong>.
        </p>
        <button type="button" className="secondary" onClick={replay}>
          <RotateCcw size={16} aria-hidden="true" /> Rejouer l'exécution
        </button>
      </div>
      <AgentGraph events={events} running={count < trace.length} />
      <AgentTrace events={events} follow={count < trace.length} />
    </section>
  );
}
