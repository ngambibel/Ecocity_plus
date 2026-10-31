/**
 * Génération d'identifiants d'opération pour l'idempotence de synchro.
 *
 * Chaque écriture terrain porte un `identifiant` stable (UUID v4) généré au moment
 * de l'action sur l'appareil, pas à l'envoi : rejouer la file après une coupure ne
 * crée donc aucun doublon côté serveur (`apps/collectes.services`).
 */

/** UUID v4. Utilise `crypto.randomUUID` si présent, sinon repli déterministe. */
export function nouvelIdentifiant(): string {
  const c = (globalThis as { crypto?: Crypto }).crypto;
  if (c?.randomUUID) return c.randomUUID();
  if (c?.getRandomValues) {
    const o = c.getRandomValues(new Uint8Array(16));
    o[6] = (o[6]! & 0x0f) | 0x40;
    o[8] = (o[8]! & 0x3f) | 0x80;
    const h = [...o].map((b) => b.toString(16).padStart(2, "0"));
    return `${h.slice(0, 4).join("")}-${h.slice(4, 6).join("")}-${h.slice(6, 8).join("")}-${h.slice(8, 10).join("")}-${h.slice(10, 16).join("")}`;
  }
  // Dernier repli (environnement sans crypto) : non cryptographique mais unique.
  return `${Date.now().toString(16)}-${Math.random().toString(16).slice(2, 14)}`;
}
