/**
 * Stockage clé/valeur persistant via Capacitor Preferences.
 *
 * Preferences fonctionne aussi sur le web (adossé à localStorage), donc une seule
 * implémentation couvre le dev navigateur et les builds natifs Android/iOS.
 */
import { Preferences } from "@capacitor/preferences";

export async function lire(cle: string): Promise<string | null> {
  const { value } = await Preferences.get({ key: cle });
  return value;
}

export async function ecrire(cle: string, valeur: string): Promise<void> {
  await Preferences.set({ key: cle, value: valeur });
}

export async function effacer(cle: string): Promise<void> {
  await Preferences.remove({ key: cle });
}

/** Lit et désérialise un JSON ; renvoie `defaut` si absent ou illisible. */
export async function lireJson<T>(cle: string, defaut: T): Promise<T> {
  const brut = await lire(cle);
  if (brut === null) return defaut;
  try {
    return JSON.parse(brut) as T;
  } catch {
    return defaut;
  }
}

export async function ecrireJson(cle: string, valeur: unknown): Promise<void> {
  await ecrire(cle, JSON.stringify(valeur));
}
