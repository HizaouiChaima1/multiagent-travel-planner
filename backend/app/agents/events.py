"""Bus d'événements des agents : ce que le frontend affiche en direct (flux SSE).

Chaque agent publie ses étapes avec `emit(...)` :
  agent_start / agent_end   début et fin du travail d'un agent
  thought                   raisonnement (chaîne de pensée) de l'agent
  tool_call / tool_result   appel d'un outil (API réelle ou données simulées) et sa réponse
  handoff                   message transmis d'un agent à un autre
Sans écouteur (tests, ancien endpoint), `emit` ne fait rien d'autre que garder la trace.
"""
import contextvars
import time
from typing import Any, Callable

_listener: contextvars.ContextVar[Callable[[dict], None] | None] = contextvars.ContextVar(
    "agent_event_listener", default=None
)
_trace: contextvars.ContextVar[list | None] = contextvars.ContextVar("agent_trace", default=None)
_t0: contextvars.ContextVar[float] = contextvars.ContextVar("agent_t0", default=0.0)


def start_run(listener: Callable[[dict], None] | None = None) -> list[dict]:
    """Démarre une exécution : renvoie la liste où toute la trace sera conservée."""
    trace: list[dict] = []
    _trace.set(trace)
    _listener.set(listener)
    _t0.set(time.perf_counter())
    return trace


def emit(type_: str, agent: str, **data: Any) -> dict:
    event = {
        "type": type_,
        "agent": agent,
        "t_ms": round((time.perf_counter() - _t0.get()) * 1000) if _t0.get() else 0,
        **data,
    }
    trace = _trace.get()
    if trace is not None:
        trace.append(event)
    listener = _listener.get()
    if listener is not None:
        try:
            listener(event)
        except Exception:  # un client déconnecté ne doit pas casser les agents
            pass
    return event


def thought(agent: str, text: str) -> None:
    emit("thought", agent, text=text)


def handoff(sender: str, receiver: str, message: str) -> None:
    emit("handoff", sender, to=receiver, message=message)


def copy_context() -> contextvars.Context:
    """Contexte à propager dans un thread (LangGraph exécute les branches parallèles en threads)."""
    return contextvars.copy_context()
