/** Configuration d'exécution de l'app Personnel. */

/** URL de base de l'API (sans `/api/v1`). Surchargée par `VITE_API_BASE_URL`. */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001";

/**
 * Fond de carte EN LIGNE auto-hébergé sur le VPS (tuiles OpenMapTiles rendues
 * par tileserver-gl, servies par Nginx sous `/tiles/`). Remplace le serveur
 * public `tile.openstreetmap.org` (politique d'usage, accès bloqué — cahier §8).
 * Les tuiles HORS LIGNE embarquées (`public/tiles/`) restent inchangées.
 */
export const TILES_URL = `${API_BASE_URL}/tiles/{z}/{x}/{y}.png`;
/** Attribution imposée par la licence OpenMapTiles + OSM. */
export const TILES_ATTRIBUTION = "&copy; OpenMapTiles &copy; OpenStreetMap contributors";

/** Identifiant de l'app pour le version-gating serveur (§9). */
export const APP_ID = "ecocity-personnel" as const;

/** Version de repli (web/dev) ; sur mobile, `App.getInfo()` fait foi. */
export const APP_VERSION = import.meta.env.VITE_APP_VERSION ?? "1.0.0";
