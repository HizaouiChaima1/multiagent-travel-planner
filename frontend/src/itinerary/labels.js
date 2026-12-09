// Libellés affichés pour les valeurs du contrat d'API.

export const CATEGORY_LABEL = {
  culture: "Culture",
  nature: "Nature",
  gastronomie: "Gastronomie",
  shopping: "Shopping",
  detente: "Détente",
  divertissement: "Spectacle",
  aventure: "Aventure",
};

export const SETTING_LABEL = { indoor: "Intérieur", outdoor: "Extérieur" };

export const AGENT_LABEL = {
  meteo: "Agent météo",
  explorateur: "Agent explorateur",
  planificateur: "Agent planificateur",
  programme: "Agent programme",
  budget: "Agent budget",
};

export const BUDGET_STATUS = {
  within_budget: { label: "Dans le budget", tone: "ok" },
  adjusted: { label: "Ajusté par l'agent budget", tone: "adjusted" },
  over_budget: { label: "Budget dépassé", tone: "over" },
};
