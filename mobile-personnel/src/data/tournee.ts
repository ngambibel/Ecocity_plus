/**
 * Chargement de la tournée du jour avec **cache hors ligne**.
 *
 * Le collecteur travaille souvent sans réseau : on garde la dernière tournée reçue en
 * Preferences et on la ressert si le réseau manque, pour que l'écran reste exploitable.
 */
import { EcoCityClient, ErreurReseau, type Tournee } from "@ecocity/api-client";

import { ecrireJson, lireJson } from "./storage";

const PREFIXE_CACHE = "ecocity.tournee.";

export type SourceTournee = "reseau" | "cache";

export interface ResultatTournee {
  tournees: Tournee[];
  source: SourceTournee;
  /** Présent si on a servi le cache faute de réseau. */
  horsLigne: boolean;
}

function cle(date: string): string {
  return `${PREFIXE_CACHE}${date}`;
}

/**
 * Charge la tournée : réseau d'abord (puis mise en cache), repli sur le cache en cas
 * d'`ErreurReseau`. Une erreur métier (auth, etc.) est propagée telle quelle.
 */
export async function chargerTournee(
  client: EcoCityClient,
  date: string,
): Promise<ResultatTournee> {
  try {
    const tournees = await client.maTournee(date);
    await ecrireJson(cle(date), tournees);
    return { tournees, source: "reseau", horsLigne: false };
  } catch (err) {
    if (err instanceof ErreurReseau) {
      const tournees = await lireJson<Tournee[]>(cle(date), []);
      return { tournees, source: "cache", horsLigne: true };
    }
    throw err;
  }
}
