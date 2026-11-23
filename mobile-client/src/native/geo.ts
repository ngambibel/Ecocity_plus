/** Position GPS de l'appareil (Capacitor Geolocation ; web via le navigateur). */
import { Geolocation } from "@capacitor/geolocation";

export interface Position {
  lat: number;
  lng: number;
}

/** Position actuelle (best-effort) pour centrer l'épingle d'inscription. */
export async function positionActuelle(): Promise<Position> {
  const perm = await Geolocation.checkPermissions();
  if (perm.location !== "granted" && perm.coarseLocation !== "granted") {
    const d = await Geolocation.requestPermissions();
    if (d.location !== "granted" && d.coarseLocation !== "granted") {
      throw new Error("Permission de localisation refusée.");
    }
  }
  const p = await Geolocation.getCurrentPosition({
    enableHighAccuracy: false,
    timeout: 10000,
    maximumAge: 60000,
  });
  return { lat: p.coords.latitude, lng: p.coords.longitude };
}
