/** Configuration d'exécution de l'app Personnel. */

/** URL de base de l'API (sans `/api/v1`). Surchargée par `VITE_API_BASE_URL`. */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001";

/** Identifiant de l'app pour le version-gating serveur (§9). */
export const APP_ID = "ecocity-personnel" as const;

/** Version de repli (web/dev) ; sur mobile, `App.getInfo()` fait foi. */
export const APP_VERSION = import.meta.env.VITE_APP_VERSION ?? "1.0.0";
