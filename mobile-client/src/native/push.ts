/**
 * Notifications push (FCM via Capacitor).
 *
 * Au premier lancement connecté : demande la permission, s'enregistre auprès de FCM,
 * et transmet le **jeton** au back-end (`enregistrerAppareil`) pour qu'il puisse pousser
 * les rappels (réabonnement, changement de programme…). No-op sur le web.
 */
import { Capacitor } from "@capacitor/core";
import { Preferences } from "@capacitor/preferences";
import { PushNotifications } from "@capacitor/push-notifications";
import type { EcoCityClient } from "@ecocity/api-client";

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

/** Met en place le push et enregistre le jeton (idempotent, natif seulement). */
export async function initialiserPush(client: EcoCityClient): Promise<void> {
  if (initialise || !Capacitor.isNativePlatform()) return;
  initialise = true;

  await PushNotifications.addListener("registration", async (token) => {
    try {
      await client.enregistrerAppareil({
        identifiant_appareil: await identifiantAppareil(),
        jeton_fcm: token.value,
        plateforme: "android",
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
