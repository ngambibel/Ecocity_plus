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
