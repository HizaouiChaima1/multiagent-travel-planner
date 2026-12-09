import { request } from "./client.js";
import { streamEvents } from "./stream.js";

/** Agent assistant : question sur un voyage, réponse en direct avec ses outils. */
export const askAssistant = (tripId, messages, onEvent) =>
  streamEvents(`/trips/${tripId}/chat`, { messages }, onEvent);

export const fetchTools = () => request("/tools", { fallback: "Impossible de charger les outils." });

export const runTool = (name, params) =>
  request(`/tools/${name}/run`, { method: "POST", body: { params }, fallback: "L'outil a échoué." });
