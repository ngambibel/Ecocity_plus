import type { LeafletMouseEvent } from "leaflet";
import { useMemo } from "react";
import { CircleMarker, MapContainer, TileLayer, useMapEvents } from "react-leaflet";

import type { Position } from "../native/geo";

/** Centre par défaut : Douala. */
const DOUALA: Position = { lat: 4.05, lng: 9.7 };

/** Capte les clics/déplacements sur la carte pour repositionner l'épingle. */
function Clics({ onChange }: { onChange: (p: Position) => void }) {
  useMapEvents({
    click: (e: LeafletMouseEvent) => onChange({ lat: e.latlng.lat, lng: e.latlng.lng }),
  });
  return null;
}

/**
 * Carte interactive pour placer l'épingle du domicile (position approximative).
 * Taper sur la carte déplace l'épingle. La précision exacte sera confirmée par un agent.
 */
export function CartePin({
  valeur,
  onChange,
}: {
  valeur: Position | null;
  onChange: (p: Position) => void;
}) {
  const centre = useMemo(() => valeur ?? DOUALA, [valeur]);

  return (
    <div className="eco-pin-map">
      <MapContainer
        center={[centre.lat, centre.lng]}
        zoom={valeur ? 16 : 13}
        style={{ height: "100%", width: "100%" }}
      >
        <TileLayer
          attribution='&copy; OpenStreetMap'
          url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
          maxZoom={19}
        />
        <Clics onChange={onChange} />
        {valeur && (
          <CircleMarker
            center={[valeur.lat, valeur.lng]}
            radius={11}
            pathOptions={{ color: "#fff", weight: 2, fillColor: "#f26a1b", fillOpacity: 1 }}
          />
        )}
      </MapContainer>
    </div>
  );
}
