/**
 * Décodage (non vérifié) du payload d'un jeton JWT, pour lire les claims côté app
 * (`role`, `nom`, `peut_voir_montants`). La signature n'est pas vérifiée ici : ces
 * claims ne servent qu'à l'affichage et au routage — l'autorisation réelle reste
 * côté serveur.
 */

export interface ClaimsJeton {
  role?: string;
  nom?: string;
  peut_voir_montants?: boolean;
  /** Ville de rattachement (null = accès global : administrateur/super-user). */
  ville_id?: string | null;
  ville_nom?: string | null;
  exp?: number;
  user_id?: string;
}

function base64UrlDecode(segment: string): string {
  const b64 = segment.replace(/-/g, "+").replace(/_/g, "/");
  const pad = b64.length % 4 ? "=".repeat(4 - (b64.length % 4)) : "";
  const brut = atob(b64 + pad);
  // Gère l'UTF-8 (noms accentués).
  const octets = Uint8Array.from(brut, (c) => c.charCodeAt(0));
  return new TextDecoder().decode(octets);
}

/** Lit les claims du jeton d'accès ; `null` si le jeton est illisible. */
export function lireClaims(jetonAcces: string): ClaimsJeton | null {
  const parties = jetonAcces.split(".");
  if (parties.length !== 3) return null;
  try {
    return JSON.parse(base64UrlDecode(parties[1]!)) as ClaimsJeton;
  } catch {
    return null;
  }
}
