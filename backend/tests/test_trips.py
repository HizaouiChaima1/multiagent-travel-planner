from datetime import timedelta

from tests.conftest import TODAY, auth_headers


def payload(**over):
    base = {
        "destination": "Paris",
        "departure_date": (TODAY + timedelta(days=30)).isoformat(),
        "return_date": (TODAY + timedelta(days=37)).isoformat(),
        "travelers": 2,
        "budget": 1500,
    }
    base.update(over)
    return base


def test_valid_request_saved_and_id_returned(client):
    r = client.post("/trips", json=payload())
    assert r.status_code == 201
    body = r.json()
    assert isinstance(body["id"], int)
    assert body["destination"] == "Paris"
    assert client.get(f"/trips/{body['id']}").json()["budget"] == 1500


def test_destination_case_insensitive(client):
    assert client.post("/trips", json=payload(destination="  rome ")).json()["destination"] == "Rome"


def test_past_departure_rejected(client):
    r = client.post("/trips", json=payload(
        departure_date=(TODAY - timedelta(days=1)).isoformat()))
    assert r.status_code == 422


def test_return_before_departure_rejected(client):
    r = client.post("/trips", json=payload(
        return_date=(TODAY + timedelta(days=10)).isoformat()))
    assert r.status_code == 422


def test_zero_or_negative_budget_rejected(client):
    assert client.post("/trips", json=payload(budget=0)).status_code == 422
    assert client.post("/trips", json=payload(budget=-50)).status_code == 422


def test_unknown_destination_rejected(client):
    assert client.post("/trips", json=payload(destination="Atlantide")).status_code == 422


def test_travelers_bounds(client):
    assert client.post("/trips", json=payload(travelers=0)).status_code == 422
    assert client.post("/trips", json=payload(travelers=11)).status_code == 422


def test_list_empty(client):
    r = client.get("/trips")
    assert r.status_code == 200
    assert r.json() == []


def test_list_returns_saved_trips_most_recent_first(client):
    first = client.post("/trips", json=payload(destination="Paris")).json()
    second = client.post("/trips", json=payload(destination="Rome")).json()
    listed = client.get("/trips").json()
    assert [t["id"] for t in listed] == [second["id"], first["id"]]
    assert [t["destination"] for t in listed] == ["Rome", "Paris"]


def test_trip_not_found(client):
    assert client.get("/trips/9999").status_code == 404


def test_delete_trip_removes_it_from_history(client):
    trip = client.post("/trips", json=payload()).json()
    assert client.delete(f"/trips/{trip['id']}").status_code == 204
    assert client.get(f"/trips/{trip['id']}").status_code == 404
    assert client.get("/trips").json() == []


def test_delete_trip_also_removes_its_itineraries(client, monkeypatch):
    monkeypatch.setenv("PLANNER_MOCK", "1")
    trip = client.post("/trips", json=payload(
        destination="Rome", departure_date="2026-12-10", return_date="2026-12-14")).json()
    assert client.post("/itineraries/generate", json={"trip_id": trip["id"]}).status_code == 201
    assert client.delete(f"/trips/{trip['id']}").status_code == 204
    assert client.get(f"/trips/{trip['id']}/itinerary").status_code == 404


def test_delete_unknown_or_foreign_trip_returns_404(client):
    assert client.delete("/trips/9999").status_code == 404
    trip = client.post("/trips", json=payload()).json()
    other = auth_headers(client, email="autre@example.com")
    assert client.delete(f"/trips/{trip['id']}", headers=other).status_code == 404
    assert client.get(f"/trips/{trip['id']}").status_code == 200
