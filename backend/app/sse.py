"""Flux Server-Sent Events : exécute un travail dans un thread et relaie ses événements."""
import json
import queue
import threading
from typing import Callable, Iterator

from app.agents.events import start_run

_END = object()


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


def run_streaming(work: Callable[[list], dict]) -> Iterator[str]:
    """`work(trace)` tourne dans un thread ; chaque emit() est envoyé au client au fil de l'eau.

    `work` renvoie l'événement final (type "done" ou "error").
    """
    q: queue.Queue = queue.Queue()

    def runner():
        trace = start_run(q.put)
        try:
            q.put(work(trace))
        except Exception as exc:  # erreur inattendue : le client reçoit un événement lisible
            q.put({"type": "error", "agent": "orchestrateur", "message": str(exc) or type(exc).__name__})
        finally:
            q.put(_END)

    threading.Thread(target=runner, daemon=True).start()
    yield sse({"type": "run_start", "agent": "orchestrateur"})
    while True:
        try:
            item = q.get(timeout=15)
        except queue.Empty:
            yield ": keep-alive\n\n"
            continue
        if item is _END:
            break
        yield sse(item)
