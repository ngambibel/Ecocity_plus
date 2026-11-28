/**
 * Notifications push.
 *
 * - **Natif** (Android/iOS via Capacitor) : FCM via `@capacitor/push-notifications`.
 * - **Web / PWA** : FCM via le SDK Firebase Web. Le jeton est enregistré côté serveur
 *   avec `plateforme: "web"` ; le back-end pousse ensuite par FCM, exactement comme pour
 *   les appareils natifs (aucune route serveur spécifique).
 *
 * Dans tous les cas : au premier lancement connecté on demande la permission, on récupère
 * le jeton et on le transmet au back-end (`enregistrerAppareil`). Idempotent.
 * Si le push web n'est pas configuré (pas de `VITE_FIREBASE_*`), c'est un no-op silencieux.
 */
import { Capacitor } from "@capacitor/core";
import { Preferences } from "@capacitor/preferences";
import type { EcoCityClient } from "@ecocity/api-client";

import { FCM_VAPID_KEY, FIREBASE_CONFIG, PUSH_WEB_ACTIF } from "../config";

const CLE_ID_APPAREIL = "ecocity.appareil.id";

/** Identifiant d'appareil stable (généré une fois, persisté). */
async function identifiantAppareil(): Promise<string> {
  const { value } = await Preferences.get({ key: CLE_ID_APPAREIL });
  if (value) return value;
  const id =
    globalThis.crypto?.randomUUID?.() ??
    `dev-${Date.now()}-${Math.random().toString(16).slice(2)}`;
  await Preferences.set({ key: CLE_ID_APPAREIL, value: id });
  return id;
}

let initialise = false;

/** Met en place le push et enregistre le jeton (idempotent). */
export async function initialiserPush(client: EcoCityClient): Promise<void> {
  if (initialise) return;
  if (Capacitor.isNativePlatform()) {
    initialise = true;
    return initialiserPushNatif(client);
  }
  if (PUSH_WEB_ACTIF) {
    initialise = true;
    return initialiserPushWeb(client);
  }
  // Push web non configuré : on ne fait rien (le reste de la PWA fonctionne).
}

/** Push natif (Capacitor / FCM). */
async function initialiserPushNatif(client: EcoCityClient): Promise<void> {
  const { PushNotifications } = await import("@capacitor/push-notifications");

  await PushNotifications.addListener("registration", async (token) => {
    try {
      await client.enregistrerAppareil({
        identifiant_appareil: await identifiantAppareil(),
        jeton_fcm: token.value,
        plateforme: Capacitor.getPlatform() === "ios" ? "ios" : "android",
      });
    } catch {
      /* réessaiera à la prochaine connexion */
    }
  });

  await PushNotifications.addListener("registrationError", () => {
    /* permission/token indisponible : on réessaiera plus tard */
  });

  const perm = await PushNotifications.checkPermissions();
  let statut = perm.receive;
  if (statut === "prompt" || statut === "prompt-with-rationale") {
    statut = (await PushNotifications.requestPermissions()).receive;
  }
  if (statut === "granted") {
    await PushNotifications.register();
  }
}

/** Push web (Firebase Cloud Messaging via le SDK Web). */
async function initialiserPushWeb(client: EcoCityClient): Promise<void> {
  try {
    if (!("Notification" in window) || !("serviceWorker" in navigator)) return;

    const { isSupported, getMessaging, getToken, onMessage } = await import("firebase/messaging");
    if (!(await isSupported())) return;

    let permission = Notification.permission;
    if (permission === "default") permission = await Notification.requestPermission();
    if (permission !== "granted") return;

    const { initializeApp, getApps } = await import("firebase/app");
    const app = getApps()[0] ?? initializeApp(FIREBASE_CONFIG);
    const messaging = getMessaging(app);

    // Firebase enregistre lui-même `/firebase-messaging-sw.js` (généré au build) pour
    // la réception en arrière-plan, sur son propre scope.
    const token = await getToken(messaging, { vapidKey: FCM_VAPID_KEY });
    if (!token) return;

    await client.enregistrerAppareil({
      identifiant_appareil: await identifiantAppareil(),
      jeton_fcm: token,
      plateforme: "web",
    });

    // Message reçu pendant que l'app est au premier plan : on affiche une notification.
    onMessage(messaging, (payload) => {
      const titre = payload.notification?.title ?? "EcoCity";
      const corps = payload.notification?.body ?? "";
      try {
        new Notification(titre, { body: corps, icon: "/pwa-192.png", badge: "/pwa-192.png" });
      } catch {
        /* l'affichage direct peut échouer selon le navigateur : ignoré */
      }
    });
  } catch {
    /* push web indisponible : on réessaiera à la prochaine session */
  }
}
