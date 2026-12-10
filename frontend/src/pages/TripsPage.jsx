import { useEffect, useState } from "react";
import { deleteTrip, fetchTrips } from "../api/trips.js";
import TripList from "../components/TripList.jsx";

/** Historique des demandes de l'utilisateur connecté. */
export default function TripsPage() {
  const [trips, setTrips] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchTrips()
      .then(setTrips)
      .catch((e) => setError(e.message));
  }, []);

  async function handleDelete(trip) {
    if (!window.confirm(`Supprimer le voyage à ${trip.destination} et son itinéraire ?`)) return;
    try {
      await deleteTrip(trip.id);
      setError("");
      setTrips((current) => current.filter((t) => t.id !== trip.id));
    } catch (e) {
      setError(e.message);
    }
  }

  return (
    <main className="page">
      <TripList
        trips={trips ?? []}
        loading={trips === null && !error}
        error={error}
        onDelete={handleDelete}
      />
    </main>
  );
}
