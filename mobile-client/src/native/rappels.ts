/**
 * Rappels de réabonnement **locaux** (relais hors-ligne du push serveur).
 *
 * Le serveur envoie déjà un rappel push **chaque jour pendant les 7 derniers jours** de
 * l'abonnement. Mais le push n'arrive pas si l'appareil est hors ligne/sans FCM. Ce module
 * prend alors le relais, côté appareil, **sans réseau** :
 *
 * 1. on mémorise les dates de fin d'abonnement dans un cache lisible par le service worker ;
 * 2. on enregistre une **synchronisation périodique en arrière-plan** (Chromium, PWA installée) :
 *    le SW se réveille ~1×/jour et affiche une notification **sonore** si une échéance tombe
 *    dans les 7 jours, même app fermée et hors ligne ;
 * 3. à chaque ouverture, on demande au SW de vérifier tout de suite (repli pour les plateformes
 *    sans synchronisation périodique, ex. iOS).
 *
 * La notification locale et la notification push partagent le même marqueur « déjà notifié
 * aujourd'hui » n'est pas possible (processus distincts) : au pire le client reçoit deux rappels
 * le même jour, ce qui reste un rappel. Tout est best-effort : aucune erreur ne remonte à l'UI.
 */
import type { EcoCityClient } from "@ecocity/api-client";

const CACHE = "ecocity-rappels";
const CLE_FINS = "/__rappels/fins";
const TAG_SYNC = "ecocity-rappels";
const UN_JOUR_MS = 24 * 60 * 60 * 1000;

/** Écrit les dates de fin d'abonnement dans un cache que le service worker relit hors ligne. */
async function memoriserEcheances(fins: string[]): Promise<void> {
  if (!("caches" in globalThis)) return;
  const cache = await caches.open(CACHE);
  await cache.put(CLE_FINS, new Response(JSON.stringify(fins), {
    headers: { "Content-Type": "application/json" },
  }));
}

/** Met en place le relais local des rappels (idempotent, best-effort). */
export async function programmerRappelsLocaux(client: EcoCityClient): Promise<void> {
  try {
    if (!("serviceWorker" in navigator) || !("Notification" in window)) return;

    // Échéances : on alimente le cache lu par le SW (les données viennent de l'API, mises en
    // cache par ailleurs ; ici on les fige explicitement pour un accès hors ligne fiable).
    try {
      const domiciles = await client.mesDomiciles();
      const fins = domiciles
        .map((d) => d.abonnement_fin)
        .filter((f): f is string => Boolean(f));
      await memoriserEcheances(fins);
    } catch {
      /* hors ligne : le SW relira la dernière liste connue */
    }

    const reg = await navigator.serviceWorker.ready;

    // Les rappels locaux ne dépendent pas de FCM : si la permission est encore « default »,
    // on la demande (best-effort, même logique que le push web). Refus explicite → on s'arrête.
    let permission = Notification.permission;
    if (permission === "default") permission = await Notification.requestPermission();
    if (permission !== "granted") return;

    // Synchronisation périodique en arrière-plan (Chromium + PWA installée).
    const regSync = reg as ServiceWorkerRegistration & {
      periodicSync?: { register: (tag: string, opts: { minInterval: number }) => Promise<void> };
    };
    if (regSync.periodicSync) {
      try {
        const perm = await (navigator.permissions as Permissions & {
          query: (d: { name: string }) => Promise<PermissionStatus>;
        }).query({ name: "periodic-background-sync" });
        if (perm.state !== "denied") {
          await regSync.periodicSync.register(TAG_SYNC, { minInterval: UN_JOUR_MS });
        }
      } catch {
        /* non supporté : on se repose sur le repli à l'ouverture */
      }
    }

    // Repli à l'ouverture : le SW vérifie immédiatement les échéances connues.
    reg.active?.postMessage({ type: "verifier-rappels" });
  } catch {
    /* relais indisponible : réessaiera à la prochaine session */
  }
}
