import type { Arret } from "@ecocity/api-client";
import type { LatLngBoundsExpression, LatLngExpression } from "leaflet";
import { useEffect, useMemo } from "react";
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from "react-leaflet";

import { type ArretCarto, arretCliquable, couleurArret } from "../data/carte";
import type { PositionAppareil } from "../native/geo";

export type { ArretCarto, StatutLocalArret } from "../data/carte";
export { arretCliquable, couleurArret } from "../data/carte";

/** Centre par défaut : Douala, si aucune position ni aucun arrêt géolocalisé. */
const CENTRE_DOUALA: LatLngExpression = [4.05, 9.7];

/** Pixel transparent : évite l'icône « image cassée » pour une tuile absente. */
const PIXEL_TRANSPARENT =
  "data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw==";

/** Ajuste la vue pour englober tous les points (arrêts + collecteur). */
function AjusterVue({ points }: { points: LatLngExpression[] }) {
  const carte = useMap();
  // Clé stable : recadre quand l'ensemble des coordonnées change.
  const cle = points.map((p) => (Array.isArray(p) ? `${p[0]},${p[1]}` : "")).join("|");
  useEffect(() => {
    const premier = points[0];
    if (!premier) return;
    if (points.length === 1) {
      carte.setView(premier, 16);
      return;
    }
    const bornes = points as LatLngBoundsExpression;
    carte.fitBounds(bornes, { padding: [32, 32], maxZoom: 17 });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cle, carte]);
  return null;
}

export function CarteTournee({
  arrets,
  position,
  onSelectArret,
}: {
  arrets: ArretCarto[];
  position: PositionAppareil | null;
  onSelectArret: (a: Arret) => void;
}) {
  // Coordonnées valides (lat/lng non nuls) pour le cadrage.
  const points = useMemo<LatLngExpression[]>(() => {
    const pts: LatLngExpression[] = arrets
      .filter((a) => a.arret.lat && a.arret.lng)
      .map((a) => [a.arret.lat, a.arret.lng]);
    if (position) pts.push([position.lat, position.lng]);
    return pts;
  }, [arrets, position]);

  const centre = points[0] ?? CENTRE_DOUALA;

  return (
    <MapContainer
      center={centre}
      zoom={15}
      scrollWheelZoom
      style={{ height: 300, width: "100%", borderRadius: 12 }}
    >
      {/*
        Deux couches superposées :
        - fond OpenStreetMap en ligne (repli quand il y a du réseau) ;
        - tuiles embarquées des zones par-dessus (servies HORS LIGNE, dès
          l'installation). Hors zone, la tuile locale est absente → pixel
          transparent → le fond en ligne apparaît (s'il y a du réseau).
        maxNativeZoom=16 : au-delà, les tuiles z16 sont agrandies (toujours
        visibles hors ligne), car on n'embarque pas au-delà du zoom 16.
      */}
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        maxZoom={19}
        errorTileUrl={PIXEL_TRANSPARENT}
      />
      <TileLayer
        url="tiles/{z}/{x}/{y}.png"
        minNativeZoom={12}
        maxNativeZoom={16}
        maxZoom={19}
        errorTileUrl={PIXEL_TRANSPARENT}
      />

      {/* Clients de la tournée. */}
      {arrets
        .filter((a) => a.arret.lat && a.arret.lng)
        .map((a) => {
          const couleur = couleurArret(a.arret.statut, a.statutLocal);
          const cliquable = arretCliquable(a);
          return (
            <CircleMarker
              key={a.arret.collecte_id}
              center={[a.arret.lat, a.arret.lng]}
              radius={10}
              pathOptions={{
                color: "#ffffff",
                weight: 2,
                fillColor: couleur,
                fillOpacity: 0.95,
              }}
              eventHandlers={{
                click: () => {
                  if (cliquable) onSelectArret(a.arret);
                },
              }}
            >
              <Tooltip direction="top" offset={[0, -8]}>
                <strong>
                  {a.arret.ordre}. {a.arret.client}
                </strong>
                <br />
                {a.arret.statut === "effectuee"
                  ? "Collecté"
                  : a.statutLocal === "en_file"
                    ? "En file de synchro"
                    : a.arret.statut === "planifiee"
                      ? "À collecter"
                      : a.arret.statut}
              </Tooltip>
            </CircleMarker>
          );
        })}

      {/* Position GPS du collecteur. */}
      {position && (
        <>
          {position.precision ? (
            <CircleMarker
              center={[position.lat, position.lng]}
              radius={Math.min(Math.max(position.precision / 4, 14), 60)}
              pathOptions={{ color: "#3880ff", weight: 1, fillColor: "#3880ff", fillOpacity: 0.12 }}
            />
          ) : null}
          <CircleMarker
            center={[position.lat, position.lng]}
            radius={8}
            pathOptions={{ color: "#ffffff", weight: 3, fillColor: "#3880ff", fillOpacity: 1 }}
          >
            <Tooltip direction="top" offset={[0, -8]}>
              Ma position
            </Tooltip>
          </CircleMarker>
        </>
      )}

      <AjusterVue points={points} />
    </MapContainer>
  );
}
