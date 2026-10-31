/** Configuration d'exécution de l'app Personnel. */

/** URL de base de l'API (sans `/api/v1`). Surchargée par `VITE_API_BASE_URL`. */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001";
