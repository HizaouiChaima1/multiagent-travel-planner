import { ArrowUpRight, Landmark, Lightbulb, Coins } from "lucide-react";
import AgentBadge from "../agents/AgentBadge.jsx";
import { formatBudget } from "../format.js";

function Source({ agent, children }) {
  return (
    <p className="insight-source">
      <AgentBadge id={agent} size="sm" />
      <span>{children}</span>
    </p>
  );
}

/** Ce que l'agent explorateur a trouvé : Wikipédia, conseils web sourcés, pays, devise. */
export default function InsightsPanel({ itinerary }) {
  const insights = itinerary.insights;
  if (!insights) return <p className="lead">Relancez les agents pour obtenir les infos destination.</p>;
  const { country, rate_eur_tnd: rate } = insights;
  const total = itinerary.cost.total;

  return (
    <div className="insights">
      <article className="insight-card insight-city">
        {insights.image && <img src={insights.image} alt={itinerary.destination} />}
        <div>
          <h3>{itinerary.destination}</h3>
          <p>{insights.summary ?? "Résumé indisponible (Wikipédia ne répond pas, ajoutez une clé Tavily)."}</p>
          {insights.wiki_url && (
            <a href={insights.wiki_url} target="_blank" rel="noreferrer" className="insight-link">
              Lire la source <ArrowUpRight size={14} aria-hidden="true" />
            </a>
          )}
          <Source agent="explorateur">wikipedia_summary()</Source>
        </div>
      </article>

      <article className="insight-card">
        <h3>
          <Lightbulb size={20} aria-hidden="true" /> Conseils trouvés sur le web
        </h3>
        {insights.tips.length ? (
          <ol className="insight-tips">
            {insights.tips.map((tip, i) => (
              <li key={i}>
                {tip.text}{" "}
                {tip.url && (
                  <a href={tip.url} target="_blank" rel="noreferrer" className="insight-link">
                    {new URL(tip.url).hostname.replace("www.", "")} <ArrowUpRight size={13} aria-hidden="true" />
                  </a>
                )}
              </li>
            ))}
          </ol>
        ) : (
          <p className="muted">Aucun résultat : la recherche web nécessite une clé Tavily (gratuite).</p>
        )}
        <Source agent="explorateur">
          web_search() via {insights.search_provider ?? "?"} puis synthèse par le LLM
        </Source>
      </article>

      <div className="insight-row">
        {country && (
          <article className="insight-card">
            <h3>
              <Landmark size={20} aria-hidden="true" /> {country.name}
            </h3>
            <dl className="insight-facts">
              <dt>Langue</dt>
              <dd>{country.languages?.join(", ")}</dd>
              <dt>Monnaie</dt>
              <dd>{country.currency}</dd>
              <dt>Indicatif</dt>
              <dd>{country.calling_code}</dd>
              {country.timezone && (
                <>
                  <dt>Fuseau</dt>
                  <dd>{country.timezone}</dd>
                </>
              )}
              {country.plugs && (
                <>
                  <dt>Prises</dt>
                  <dd>{country.plugs}</dd>
                </>
              )}
              {country.visa_tunisiens && (
                <>
                  <dt>Visa</dt>
                  <dd>{country.visa_tunisiens}</dd>
                </>
              )}
            </dl>
            <Source agent="explorateur">country_info() · {country.source}</Source>
          </article>
        )}
        {rate && (
          <article className="insight-card insight-rate">
            <h3>
              <Coins size={20} aria-hidden="true" /> Votre budget en dinars
            </h3>
            <p className="rate-big">
              {Math.round(total * rate).toLocaleString("fr-FR")} <span>TND</span>
            </p>
            <p className="muted">
              {formatBudget(total)} au taux du jour : 1 € = {rate.toFixed(3)} TND
            </p>
            <p className="muted">
              Budget prévu : {Math.round(itinerary.budget * rate).toLocaleString("fr-FR")} TND
            </p>
            <Source agent="budget">exchange_rate() · open.er-api.com</Source>
          </article>
        )}
      </div>
    </div>
  );
}
