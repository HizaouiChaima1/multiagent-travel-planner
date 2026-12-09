import { CalendarDays, MapPinned, MessageCircleQuestion, RefreshCw, Workflow } from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import AgentReplay from "../agents/AgentReplay.jsx";
import LiveRun from "../agents/LiveRun.jsx";
import ChatPanel from "../chat/ChatPanel.jsx";
import InsightsPanel from "../destination/InsightsPanel.jsx";
import TripMap from "../destination/TripMap.jsx";
import { formatDate } from "../format.js";
import AgentLog from "../itinerary/AgentLog.jsx";
import BudgetMeter from "../itinerary/BudgetMeter.jsx";
import DayTimeline from "../itinerary/DayTimeline.jsx";
import FlightCard from "../itinerary/FlightCard.jsx";
import HotelCard from "../itinerary/HotelCard.jsx";
import { useItinerary } from "../itinerary/useItinerary.js";
import "../agents/agents.css";
import "../itinerary/itinerary.css";
import "../styles/shell.css";

const TABS = [
  ["programme", "Programme", CalendarDays],
  ["agents", "Agents", Workflow],
  ["destination", "Destination", MapPinned],
];

/** US09 - vols, hôtel, programme jour par jour et coût total ; agents visibles et assistant. */
export default function ItineraryPage() {
  const { id } = useParams();
  const { trip, itinerary, status, error, generate, events } = useItinerary(id);
  const [tab, setTab] = useState("programme");
  const [chatOpen, setChatOpen] = useState(false);

  if (status === "loading") {
    return <main className="page" aria-busy="true" />;
  }

  if (status === "generating") {
    return (
      <main className="page live-page">
        <LiveRun destination={trip.destination} events={events} />
      </main>
    );
  }

  if (status === "error") {
    return (
      <main className="page">
        <h1>Itinéraire indisponible</h1>
        <p className="error banner" role="alert">
          {error}
        </p>
        <div className="actions">
          {trip && (
            <button type="button" className="secondary" onClick={generate}>
              Réessayer
            </button>
          )}
          <Link to="/planifier">Modifier la demande</Link>
        </div>
      </main>
    );
  }

  const travelers = itinerary.travelers;
  const trace = itinerary.trace ?? [];
  return (
    <div className="shell itinerary">
      <aside className="panel itinerary-panel">
        <div>
          <p className="itinerary-city">{itinerary.destination}</p>
          <p className="promise">
            Du {formatDate(itinerary.departure_date)} au {formatDate(itinerary.return_date)},{" "}
            {travelers} {travelers > 1 ? "voyageurs" : "voyageur"}
          </p>
        </div>
        <BudgetMeter itinerary={itinerary} />
        <AgentLog steps={itinerary.steps ?? []} />
        <button type="button" className="regenerate" onClick={generate}>
          <RefreshCw size={16} aria-hidden="true" /> Relancer les agents en direct
        </button>
      </aside>

      <main className="content itinerary-content">
        <div className="itinerary-tabs" role="tablist">
          {TABS.map(([key, label, Icon]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={tab === key}
              onClick={() => setTab(key)}
            >
              <Icon size={17} aria-hidden="true" />
              {label}
              {key === "agents" && trace.length > 0 && <span className="tab-count">{trace.length}</span>}
            </button>
          ))}
        </div>

        {tab === "programme" && (
          <div className="tab-panel" role="tabpanel">
            <section className="travel" aria-label="Vols et hôtel">
              <FlightCard label="Vol aller" flight={itinerary.outbound_flight} travelers={travelers} />
              <FlightCard label="Vol retour" flight={itinerary.return_flight} travelers={travelers} />
              <HotelCard hotel={itinerary.hotel} nights={itinerary.nights} />
            </section>
            <DayTimeline itinerary={itinerary} />
          </div>
        )}
        {tab === "agents" && (
          <div className="tab-panel" role="tabpanel">
            <AgentReplay trace={trace} />
          </div>
        )}
        {tab === "destination" && (
          <div className="tab-panel" role="tabpanel">
            <InsightsPanel itinerary={itinerary} />
            <TripMap places={itinerary.places ?? []} />
          </div>
        )}
      </main>

      {!chatOpen && (
        <button type="button" className="chat-fab" onClick={() => setChatOpen(true)}>
          <MessageCircleQuestion size={20} aria-hidden="true" /> Demander aux agents
        </button>
      )}
      <ChatPanel trip={trip} open={chatOpen} onClose={() => setChatOpen(false)} />
    </div>
  );
}
