# Changelog

## 0.2.0 - 2026-12-10

### Ajouté
- `DELETE /trips/{id}` : supprime un voyage et tous ses itinéraires. Un voyage d'un autre utilisateur renvoie `404`.
- Page **Mes voyages** : bouton corbeille (avec confirmation) pour supprimer un voyage.
- `GET /health` vérifie la base de données et renvoie la version de l'API ; `503` si la base est injoignable.
- `tests/test_openapi_contract.py` : vérifie que `openapi.yaml` documente toutes les routes servies.

### Modifié
- `openapi.yaml` passe en 0.2.0 et documente les routes qui manquaient : génération en direct (`/itineraries/generate/stream`), chat de l'agent assistant (`/trips/{id}/chat`), outils (`/tools`, `/tools/{name}/run`), suppression d'un voyage et nouvelle réponse de `/health`.
- README : routes ajoutées, nombre de tests, lien vers ce changelog.

### Corrigé
- Les tests backend fixent la date du jour : plusieurs tests créaient des voyages au 10 décembre 2026 et auraient échoué dès le lendemain.

## 0.1.0

- Première version livrée : six agents (météo, explorateur, planificateur, programme, budget, assistant), suivi en direct (SSE), authentification JWT, Docker Compose et CI.
