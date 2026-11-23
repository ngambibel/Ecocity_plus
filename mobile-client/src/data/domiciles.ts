/**
 * Chargement des domiciles avec **cache hors-ligne**.
 *
 * Le client doit pouvoir afficher son QR sans réseau : on garde la dernière liste reçue
 * (jeton QR inclus) en Preferences et on la ressert si le réseau manque.
 */
import { type DomicileResume, EcoCityClient, ErreurReseau } from "@ecocity/api-client";

import { ecrire, lire } from "./storage";

const CLE_CACHE = "ecocity.client.domiciles";

export interface ResultatDomiciles {
  domiciles: DomicileResume[];
  horsLigne: boolean;
}

/** Réseau d'abord (puis mise en cache), repli sur le cache en cas d'`ErreurReseau`. */
export async function chargerDomiciles(client: EcoCityClient): Promise<ResultatDomiciles> {
  try {
    const domiciles = await client.mesDomiciles();
    await ecrire(CLE_CACHE, JSON.stringify(domiciles));
    return { domiciles, horsLigne: false };
  } catch (err) {
    if (err instanceof ErreurReseau) {
      const brut = await lire(CLE_CACHE);
      const domiciles = brut ? (JSON.parse(brut) as DomicileResume[]) : [];
      return { domiciles, horsLigne: true };
    }
    throw err;
  }
}

/** Lit le cache sans réseau (pour un affichage immédiat du QR). */
export async function domicilesEnCache(): Promise<DomicileResume[]> {
  const brut = await lire(CLE_CACHE);
  return brut ? (JSON.parse(brut) as DomicileResume[]) : [];
}
