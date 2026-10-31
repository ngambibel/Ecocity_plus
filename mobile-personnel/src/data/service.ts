/**
 * Suivi local de la prise de service en cours, par tournée.
 *
 * La clôture a besoin de l'`id` de la prise de service renvoyé au démarrage : on le
 * garde en Preferences pour survivre à une fermeture de l'app en cours de tournée.
 */
import { effacer, lire, ecrire } from "./storage";

function cle(tourneeId: string): string {
  return `ecocity.prise.${tourneeId}`;
}

export async function enregistrerPrise(tourneeId: string, priseId: string): Promise<void> {
  await ecrire(cle(tourneeId), priseId);
}

export async function lirePrise(tourneeId: string): Promise<string | null> {
  return lire(cle(tourneeId));
}

export async function effacerPrise(tourneeId: string): Promise<void> {
  await effacer(cle(tourneeId));
}
