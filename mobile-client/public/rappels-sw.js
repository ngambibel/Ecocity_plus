/*
 * Relais hors-ligne des rappels de réabonnement.
 *
 * Importé dans le service worker Workbox (vite-plugin-pwa → workbox.importScripts). Il ajoute
 * au SW principal (scope « / ») deux déclencheurs qui affichent une notification **sonore**
 * quand une échéance d'abonnement tombe dans les 7 jours, **sans réseau** :
 *   - `periodicsync` : réveil périodique du navigateur (~1×/jour, PWA installée, Chromium) ;
 *   - message `verifier-rappels` : repli déclenché à l'ouverture de l'app par le client.
 *
 * Les dates de fin sont lues dans le cache « ecocity-rappels » (clé « /__rappels/fins »),
 * alimenté par l'app (src/native/rappels.ts). Un marqueur « dernier jour notifié » évite
 * plusieurs rappels locaux le même jour.
 */
(() => {
  const CACHE = "ecocity-rappels";
  const CLE_FINS = "/__rappels/fins";
  const CLE_MARQUEUR = "/__rappels/dernier-jour";
  const TAG_SYNC = "ecocity-rappels";
  const FENETRE_JOURS = 7;

  function jourLocalISO(d) {
    const x = new Date(d);
    x.setHours(0, 0, 0, 0);
    const z = new Date(x.getTime() - x.getTimezoneOffset() * 60000);
    return z.toISOString().slice(0, 10);
  }

  async function lireEcheances() {
    try {
      const cache = await caches.open(CACHE);
      const resp = await cache.match(CLE_FINS);
      if (!resp) return [];
      const fins = await resp.json();
      return Array.isArray(fins) ? fins : [];
    } catch {
      return [];
    }
  }

  async function dejaNotifieAujourdhui() {
    try {
      const cache = await caches.open(CACHE);
      const resp = await cache.match(CLE_MARQUEUR);
      if (!resp) return false;
      return (await resp.text()) === jourLocalISO(new Date());
    } catch {
      return false;
    }
  }

  async function marquerNotifie() {
    try {
      const cache = await caches.open(CACHE);
      await cache.put(CLE_MARQUEUR, new Response(jourLocalISO(new Date())));
    } catch {
      /* ignore */
    }
  }

  /** Nombre de jours (>= 0) avant la plus proche échéance dans la fenêtre, sinon null. */
  function joursAvantProchaine(fins) {
    const auj = new Date();
    auj.setHours(0, 0, 0, 0);
    let min = null;
    for (const f of fins) {
      if (!f) continue;
      const d = new Date(`${f}T00:00:00`);
      d.setHours(0, 0, 0, 0);
      const jours = Math.round((d.getTime() - auj.getTime()) / 86400000);
      if (jours >= 0 && jours <= FENETRE_JOURS && (min === null || jours < min)) min = jours;
    }
    return min;
  }

  async function verifierEtNotifier() {
    if (await dejaNotifieAujourdhui()) return;
    const fins = await lireEcheances();
    const jours = joursAvantProchaine(fins);
    if (jours === null) return;

    const titre =
      jours <= 0
        ? "Ton abonnement EcoCity expire aujourd'hui"
        : jours === 1
          ? "Ton abonnement EcoCity expire demain"
          : `Ton abonnement EcoCity expire dans ${jours} jours`;

    await marquerNotifie();
    await self.registration.showNotification(titre, {
      body: "Renouvelle pour continuer ta collecte.",
      icon: "/pwa-192.png",
      badge: "/pwa-192.png",
      tag: "ecocity-reabonnement",
      renotify: true,
      requireInteraction: jours <= 1,
      silent: false, // joue le son système de notification
      vibrate: [200, 100, 200],
      data: { url: "/" },
    });
  }

  self.addEventListener("periodicsync", (event) => {
    if (event.tag === TAG_SYNC) event.waitUntil(verifierEtNotifier());
  });

  self.addEventListener("message", (event) => {
    if (event.data && event.data.type === "verifier-rappels") {
      event.waitUntil(verifierEtNotifier());
    }
  });

  self.addEventListener("notificationclick", (event) => {
    if (event.notification.tag !== "ecocity-reabonnement") return;
    event.notification.close();
    const url = (event.notification.data && event.notification.data.url) || "/";
    event.waitUntil(
      self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((liste) => {
        for (const c of liste) {
          if ("focus" in c) return c.focus();
        }
        return self.clients.openWindow(url);
      }),
    );
  });
})();
