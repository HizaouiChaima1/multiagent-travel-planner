import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

const KIND = {
  city: { color: "#132238", label: "Centre-ville" },
  hotel: { color: "#d9921a", label: "Hôtel" },
  activity: { color: "#1b8a9a", label: "Activité" },
};

/** Carte OpenStreetMap (Leaflet) : hôtel et activités géocodés par l'agent programme. */
export default function TripMap({ places }) {
  const box = useRef(null);

  useEffect(() => {
    if (!box.current || !places.length) return undefined;
    const map = L.map(box.current, { scrollWheelZoom: false });
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "© OpenStreetMap",
    }).addTo(map);
    const markers = places.map((p, i) => {
      const k = KIND[p.kind];
      const icon = L.divIcon({
        className: "map-pin",
        html: `<span style="background:${k.color}">${p.kind === "hotel" ? "H" : p.kind === "city" ? "◎" : i}</span>`,
        iconSize: [28, 28],
        iconAnchor: [14, 14],
      });
      return L.marker([p.lat, p.lon], { icon })
        .addTo(map)
        .bindPopup(`<strong>${p.name}</strong><br>${k.label}${p.approx ? " (position approximative)" : ""}`);
    });
    map.fitBounds(L.featureGroup(markers).getBounds().pad(0.2), { maxZoom: 14 });
    return () => map.remove();
  }, [places]);

  if (!places.length) return <p className="lead">Carte indisponible (géocodage hors ligne).</p>;
  return (
    <figure className="trip-map">
      <div ref={box} className="trip-map-canvas" />
      <figcaption>
        {Object.entries(KIND).map(([kind, k]) => (
          <span key={kind}>
            <i style={{ background: k.color }} /> {k.label}
          </span>
        ))}
        <span className="map-source">Géocodage Nominatim · fond OpenStreetMap</span>
      </figcaption>
    </figure>
  );
}
