/**
 * Erreurs côté client, calquées sur le handler DRF `{code, message}`
 * (`apps/core/api.py`). Le `code` métier est stable et sert à l'affichage traduit.
 */

/** Erreur métier renvoyée par l'API (`{code, message}`), avec le statut HTTP. */
export class ApiError extends Error {
  readonly code: string;
  readonly statut: number;
  /** Corps brut de la réponse, pour les cas non métier (validation DRF, etc.). */
  readonly corps: unknown;

  constructor(statut: number, code: string, message: string, corps?: unknown) {
    super(message);
    this.name = "ApiError";
    this.statut = statut;
    this.code = code;
    this.corps = corps;
  }

  /** `true` si l'erreur est définitive : la rejouer ne changera rien (4xx). */
  get estDefinitive(): boolean {
    return this.statut >= 400 && this.statut < 500;
  }

  /** `true` si l'authentification a expiré (jeton à rafraîchir / reconnexion). */
  get estAuth(): boolean {
    return this.statut === 401;
  }
}

/** Erreur de transport : pas de réponse (hors ligne, DNS, timeout). Rejouable. */
export class ErreurReseau extends Error {
  readonly cause?: unknown;

  constructor(message = "Réseau indisponible.", cause?: unknown) {
    super(message);
    this.name = "ErreurReseau";
    this.cause = cause;
  }
}
