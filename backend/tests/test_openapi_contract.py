"""Le contrat openapi.yaml décrit toutes les routes réellement servies par l'API."""
from pathlib import Path

import yaml

SPEC = Path(__file__).resolve().parents[2] / "openapi.yaml"


def operations(paths: dict) -> set[tuple[str, str]]:
    return {(method.upper(), path) for path, item in paths.items() for method in item
            if method in {"get", "post", "put", "patch", "delete"}}


def test_openapi_yaml_documents_every_route(anon_client):
    served = operations(anon_client.get("/openapi.json").json()["paths"])
    documented = operations(yaml.safe_load(SPEC.read_text(encoding="utf-8"))["paths"])
    assert served - documented == set(), "routes absentes de openapi.yaml"
