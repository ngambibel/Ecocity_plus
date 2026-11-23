/**
 * Position GPS de l'appareil (Capacitor Geolocation ; impl. web via le navigateur).
 *
 * La position sert au **géorepérage 50 m** côté serveur : on demande la haute précision.
 */
import { Geolocation } from "@capacitor/geolocation";

export interface PositionAppareil {
  lat: number;
  lng: number;
  precision?: number;
}

export async function positionActuelle(): Promise<PositionAppareil> {
  const p = await Geolocation.getCurrentPosition({
    enableHighAccuracy: true,
    timeout: 10000,
    maximumAge: 0,
  });
  return {
    lat: p.coords.latitude,
    lng: p.coords.longitude,
    precision: p.coords.accuracy,
  };
}

/**
 * Suit la position de l'appareil en continu (carte de tournée).
 *
 * Appelle `onPosition` à chaque relevé et `onErreur` en cas d'échec
 * (permission refusée, GPS indisponible). Renvoie une fonction d'arrêt
 * à appeler au démontage pour libérer la veille GPS.
 */
export function suivrePosition(
  onPosition: (p: PositionAppareil) => void,
  onErreur?: (message: string) => void,
): () => void {
  let idVeille: string | null = null;
  let actif = true;

  const demarrer = async () => {
    try {
      // Permission : no-op si déjà accordée, sinon on la demande.
      const perm = await Geolocation.checkPermissions();
      if (perm.location !== "granted" && perm.coarseLocation !== "granted") {
        const demande = await Geolocation.requestPermissions();
        if (demande.location !== "granted" && demande.coarseLocation !== "granted") {
          onErreur?.("Permission de localisation refusée.");
          return;
        }
      }

      // Premier point rapide (réseau/cache, même grossier) pour afficher
      // immédiatement un repère — précieux en intérieur où le GPS tarde.
      try {
        const p0 = await Geolocation.getCurrentPosition({
          enableHighAccuracy: false,
          timeout: 10000,
          maximumAge: 60000,
        });
        if (actif) {
          onPosition({ lat: p0.coords.latitude, lng: p0.coords.longitude, precision: p0.coords.accuracy });
        }
      } catch {
        // Pas de point rapide — le suivi ci-dessous prendra le relais.
      }

      // Suivi continu, haute précision (se raffine en extérieur).
      idVeille = await Geolocation.watchPosition(
        { enableHighAccuracy: true, timeout: 20000, maximumAge: 5000 },
        (position, err) => {
          if (!actif) return;
          if (err) {
            onErreur?.(err.message ?? "Position indisponible.");
            return;
          }
          if (position) {
            onPosition({
              lat: position.coords.latitude,
              lng: position.coords.longitude,
              precision: position.coords.accuracy,
            });
          }
        },
      );
      // Veille déjà annulée avant l'obtention de l'identifiant.
      if (!actif) void Geolocation.clearWatch({ id: idVeille });
    } catch (e) {
      onErreur?.(e instanceof Error ? e.message : "Position indisponible.");
    }
  };

  void demarrer();

  return () => {
    actif = false;
    if (idVeille) void Geolocation.clearWatch({ id: idVeille });
  };
}
