import type { Arret } from "@ecocity/api-client";

/** Statut optimiste d'un arrêt déduit de la file de synchro. */
export type StatutLocalArret = "en_file" | "echec" | null;

/** Un arrêt enrichi de son statut local (file de synchro) pour la carte. */
export interface ArretCarto {
  arret: Arret;
  statutLocal: StatutLocalArret;
}

/**
 * Couleur du marqueur d'un client selon l'avancement de la collecte.
 * Vert = collecté, rouge = à collecter, orange = en file de synchro.
 */
export function couleurArret(statut: Arret["statut"], statutLocal: StatutLocalArret): string {
  if (statutLocal === "en_file") return "#ff9f0a"; // orange : collecte en cours de synchro
  if (statutLocal === "echec") return "#c0392b"; // rouge sombre : échec de synchro
  switch (statut) {
    case "effectuee":
      return "#2dd36f"; // vert : collecté
    case "manquee":
      return "#92949c"; // gris : manqué
    case "annulee_ferie":
      return "#5260ff";
    case "retiree_absence":
      return "#ffc409";
    default:
      return "#eb445a"; // rouge : à collecter
  }
}

/** Un arrêt est sélectionnable s'il reste à faire et n'est pas déjà en file. */
export function arretCliquable(a: ArretCarto): boolean {
  return a.arret.statut === "planifiee" && a.statutLocal !== "en_file";
}
