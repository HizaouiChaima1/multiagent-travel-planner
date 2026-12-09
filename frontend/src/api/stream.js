import { readToken } from "../auth/session.js";

const API_URL = import.meta.env?.VITE_API_URL ?? "http://localhost:8000";

/**
 * POST qui renvoie un flux Server-Sent Events (agents en direct).
 * Appelle onEvent(event) pour chaque événement ; renvoie le dernier (done / answer / error).
 */
export async function streamEvents(path, body, onEvent, { signal } = {}) {
  const headers = { "Content-Type": "application/json", Accept: "text/event-stream" };
  const token = readToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: "POST",
      headers,
      body: JSON.stringify(body),
      signal,
    });
  } catch {
    throw new Error("Le serveur ne répond pas. Vérifiez que l'API est démarrée.");
  }
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    const error = new Error(typeof data?.detail === "string" ? data.detail : "Les agents n'ont pas pu démarrer.");
    error.status = res.status;
    throw error;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let last = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      const event = JSON.parse(line.slice(5));
      last = event;
      onEvent(event);
    }
  }
  return last;
}
