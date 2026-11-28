/** Configuration d'exécution de l'app Client. */

/** URL de base de l'API (sans `/api/v1`). Surchargée par `VITE_API_BASE_URL`. */
export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8001";

/**
 * Fond de carte auto-hébergé sur le VPS (tuiles OpenMapTiles rendues par
 * tileserver-gl, servies par Nginx sous `/tiles/`). On n'utilise plus le
 * serveur public `tile.openstreetmap.org` : sa politique d'usage interdit la
 * production et bloquait l'accès (cahier §8, tuiles de carte).
 */
export const TILES_URL = `${API_BASE_URL}/tiles/{z}/{x}/{y}.png`;
/** Attribution imposée par la licence OpenMapTiles + OSM. */
export const TILES_ATTRIBUTION = "&copy; OpenMapTiles &copy; OpenStreetMap contributors";

/** Identifiant de l'app pour le version-gating serveur (§9). */
export const APP_ID = "ecocity-client" as const;

/** Version de repli (web/dev) ; sur mobile, `App.getInfo()` fait foi. */
export const APP_VERSION = import.meta.env.VITE_APP_VERSION ?? "1.0.0";

/**
 * Configuration Firebase **Web** (FCM) pour le push de la PWA. Fournie au build par
 * variables d'environnement (console Firebase → Paramètres → Vos applications → Web).
 * Ces valeurs sont une configuration publique côté client (pas des secrets).
 * Vide ⇒ push web inactif (le reste de la PWA fonctionne).
 */
export const FIREBASE_CONFIG = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY ?? "",
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN ?? "",
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID ?? "",
  messagingSenderId: import.meta.env.VITE_FIREBASE_MESSAGING_SENDER_ID ?? "",
  appId: import.meta.env.VITE_FIREBASE_APP_ID ?? "",
} as const;

/** Clé publique VAPID « Web Push certificates » (console Firebase → Cloud Messaging). */
export const FCM_VAPID_KEY = import.meta.env.VITE_FCM_VAPID_KEY ?? "";

/** Le push web n'est tenté que si la configuration Firebase minimale est présente. */
export const PUSH_WEB_ACTIF = Boolean(
  FIREBASE_CONFIG.apiKey && FIREBASE_CONFIG.projectId && FIREBASE_CONFIG.messagingSenderId && FCM_VAPID_KEY,
);
