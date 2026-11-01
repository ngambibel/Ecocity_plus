/** Stockage clé/valeur persistant via Capacitor Preferences (web + natif). */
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
