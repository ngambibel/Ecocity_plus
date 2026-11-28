/**
 * Génère `public/firebase-messaging-sw.js` à partir des variables d'environnement
 * `VITE_FIREBASE_*` au moment du build. Ce worker reçoit les notifications push FCM
 * en arrière-plan (app fermée). La configuration Firebase Web est publique (pas un secret).
 *
 * Sans configuration, on écrit un worker inactif : la PWA reste pleinement fonctionnelle,
 * seul le push est en veille jusqu'à ce que les variables soient fournies.
 */
import { mkdirSync, writeFileSync } from "node:fs";

const FIREBASE_VERSION = "10.14.1";
const env = process.env;

const cfg = {
  apiKey: env.VITE_FIREBASE_API_KEY ?? "",
  authDomain: env.VITE_FIREBASE_AUTH_DOMAIN ?? "",
  projectId: env.VITE_FIREBASE_PROJECT_ID ?? "",
  messagingSenderId: env.VITE_FIREBASE_MESSAGING_SENDER_ID ?? "",
  appId: env.VITE_FIREBASE_APP_ID ?? "",
};

const configure = Boolean(cfg.apiKey && cfg.projectId && cfg.messagingSenderId);

const contenu = configure
  ? `/* Généré automatiquement au build (gen-firebase-sw.mjs) — ne pas éditer. */
importScripts("https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/${FIREBASE_VERSION}/firebase-messaging-compat.js");

firebase.initializeApp(${JSON.stringify(cfg)});
const messaging = firebase.messaging();

messaging.onBackgroundMessage((payload) => {
  const n = (payload && payload.notification) || {};
  const data = (payload && payload.data) || {};
  self.registration.showNotification(n.title || "EcoCity", {
    body: n.body || "",
    icon: "/pwa-192.png",
    badge: "/pwa-192.png",
    data,
  });
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const cible = (event.notification.data && event.notification.data.lien) || "/";
  event.waitUntil(
    self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((liste) => {
      for (const c of liste) {
        if ("focus" in c) return c.focus();
      }
      return self.clients.openWindow(cible);
    }),
  );
});
`
  : `/* Push web non configuré (aucune variable VITE_FIREBASE_*). Worker inactif. */
`;

mkdirSync("public", { recursive: true });
writeFileSync("public/firebase-messaging-sw.js", contenu);
console.log(`[gen-firebase-sw] public/firebase-messaging-sw.js généré (${configure ? "configuré" : "inactif"}).`);
