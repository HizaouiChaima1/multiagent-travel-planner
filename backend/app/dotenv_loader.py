"""Hors Docker : charge le .env du projet au démarrage de l'API."""
import os
from pathlib import Path


def _load_dotenv() -> None:
    """Hors Docker : lit le .env du projet (sans écraser les variables déjà définies)."""
    for path in (Path(__file__).resolve().parents[2] / ".env", Path(__file__).resolve().parents[1] / ".env"):
        if path.is_file():
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, _, value = line.partition("=")
                    if value.strip():
                        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


if "PYTEST_CURRENT_TEST" not in os.environ and os.getenv("OFFLINE_TOOLS") != "1":
    _load_dotenv()
