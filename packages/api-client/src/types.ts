/**
 * Types du domaine terrain, calqués sur les serializers DRF (`apps/collectes/api`).
 *
 * Règle métier (§2) : aucun montant n'est exposé au collecteur — ces types ne
 * contiennent donc jamais de tarif ni de prix.
 */

/** Jetons renvoyés par `POST /api/v1/auth/token/` (SimpleJWT). */
export interface JetonsAuth {
  access: string;
  refresh: string;
}

/** Méthode de validation d'un passage. */
export type MethodePassage = "qr" | "photo";

/**
 * Statut d'un passage, calqué sur `collectes.models.StatutPassage`. `collecte` = validé ;
 * les autres sont des incidents (le serializer d'incident exclut `collecte`).
 * `client_absent` couvre « poubelle absente / client absent » et ouvre une décision.
 */
export type StatutPassage = "collecte" | "client_absent" | "acces_impossible" | "refus";

/** Statut d'un arrêt (collecte planifiée) côté collecteur. */
export type StatutArret =
  | "planifiee"
  | "effectuee"
  | "manquee"
  | "annulee_ferie"
  | "retiree_absence";

/** Un arrêt de la tournée vu par le collecteur (sans tarif). */
export interface Arret {
  collecte_id: string;
  ordre: number;
  statut: StatutArret;
  date_effective: string; // AAAA-MM-JJ
  client: string;
  repere: string;
  volume: string;
  lat: number;
  lng: number;
}

/** Une tournée du jour. */
export interface Tournee {
  tournee_id: string;
  zone: string;
  date: string; // AAAA-MM-JJ
  statut: string;
  arrets: Arret[];
}

/** Position GPS + horodatage de l'appareil, communs aux validations. */
export interface Releve {
  /** Identifiant unique de l'opération sur l'appareil (idempotence de synchro). */
  identifiant: string;
  /** Horodatage ISO 8601 pris sur l'appareil. */
  horodatage: string;
  lat: number;
  lng: number;
  precision?: number;
}

/** Entrée de validation d'un passage (scan QR ou id de collecte). */
export interface ValiderPassageEntree extends Releve {
  /** Jeton scanné sur le QR du domicile (prioritaire). */
  jeton?: string;
  /** Id de la collecte planifiée (si pas de QR). */
  collecte?: string;
  methode?: MethodePassage;
  /** Photo (data URI / référence) si validation par photo. */
  photo?: string;
}

/** Résultat d'une validation de passage. */
export interface PassageResultat {
  passage_id: string;
  statut: StatutPassage;
  distance_m: number;
}

/** Entrée de déclaration d'incident (photo obligatoire). */
export interface IncidentEntree extends Releve {
  collecte: string;
  statut: Exclude<StatutPassage, "collecte">;
  photo: string;
}

/** Résultat d'un incident ; `decision_id` non nul si « client absent ». */
export interface IncidentResultat {
  passage_id: string;
  statut: StatutPassage;
  decision_id: string | null;
}

/** Entrée de prise de service (check-list bloquante). */
export interface PriseServiceEntree {
  tournee: string;
  km_depart: number;
  /** Points de la check-list : `true` = conforme ; un point `false` bloque le départ. */
  checklist?: Record<string, boolean>;
  photo_jauge?: string;
}

/** Entrée de clôture de service. */
export interface CloturerServiceEntree {
  prise: string;
  km_arrivee: number;
}

/** Une décision d'absence en attente (vue superviseur). */
export interface DecisionAbsence {
  decision_id: string;
  client: string;
  repere: string;
  date: string;
  photo: string;
}

/** Choix du superviseur sur une absence. */
export type ChoixAbsence = "effectuee" | "rattrapage";


// --- Compte client (app Client, /api/v1/moi/) --------------------------------

/** Opérateur Mobile Money. */
export type Operateur = "mtn" | "orange";

/** Résumé d'un domicile du compte (carte « mes domiciles »). */
/** Montants de renouvellement par durée (clés « 1 » / « 3 » / « 6 »). */
export type MontantsRenouvellement = Record<string, number>;

export interface DomicileResume {
  domicile_id: string;
  repere: string;
  zone: string;
  statut: string;
  /** Fin de l'abonnement courant/à venir (ISO date) ou null. */
  abonnement_fin: string | null;
  /** Montants de renouvellement par durée (vide si aucun tarif validé). */
  montants: MontantsRenouvellement;
  /** Jeton du QR du domicile (affichage hors-ligne). null tant que l'agent n'a pas posé le QR. */
  qr_jeton?: string | null;
}

/** Domicile résolu par un scan QR, prêt pour le renouvellement. */
export interface DomicileRenouvellement {
  domicile_id: string;
  repere: string;
  zone: string;
  statut: string;
  montants: MontantsRenouvellement;
}

/** Une collecte du programme d'un domicile. */
export interface CollecteResume {
  date: string;
  statut: StatutArret;
  type: string;
}

export interface ProgrammeDomicile {
  domicile: DomicileResume;
  collectes: CollecteResume[];
}

/** Un paiement du compte (montant visible : c'est son argent). */
export interface PaiementResume {
  reference: string;
  montant: number;
  moyen: string;
  operateur: string;
  statut: string;
  duree_mois: number;
  date: string;
  abonnement_fin?: string | null;
}

/** Entrée de renouvellement (bouton ou scan QR). */
export interface RenouvellementEntree {
  domicile_id: string;
  duree_mois: number;
  operateur: Operateur;
  /** Numéro Mobile Money à débiter (E.164). Si omis, le serveur débite le numéro du compte. */
  payeur?: string;
  origine?: "bouton" | "scan_qr";
}

/** Réponse d'une initiation de renouvellement. */
export interface RenouvellementResultat {
  reference: string;
  statut: string;
  montant: number;
  lien: string;
}


// --- Agent commercial (/api/v1/agent/) ---------------------------------------

/** Entrée d'enrôlement d'un domicile par l'agent (GPS < 15 m exigé côté serveur). */
export interface EnrolementEntree {
  nom: string;
  telephone: string;
  lat: number;
  lng: number;
  precision: number;
  email?: string;
  repere?: string;
  nb_personnes?: number;
  volume?: "petit" | "moyen" | "gros";
  montant_mensuel?: number;
  /** L'agent indique que le client a **payé l'abonnement à l'avance** : ouvre l'abonnement
   *  (encaissé par l'agent) et accorde une **livraison de gaz offerte** (frais de livraison). */
  paye_a_lavance?: boolean;
  /** Durée payée à l'avance (mois), 1 par défaut. */
  duree_mois?: number;
}

/** Résultat d'un enrôlement : domicile créé + QR attribué. */
export interface EnrolementResultat {
  domicile_id: string;
  client: string;
  zone: string | null;
  hors_zone: boolean;
  qr_jeton: string;
  /** Chemin de la fiche PDF du QR (même rendu que le dashboard), à télécharger sur place. */
  qr_pdf: string;
  statut: string;
  /** Vrai si l'abonnement a été payé à l'avance et la livraison de gaz offerte accordée. */
  paye_a_lavance?: boolean;
  livraison_gaz_offerte?: boolean;
}

/** Entrée de création d'un tricycle par l'agent (ville forcée à celle de l'agent, côté serveur). */
export interface TricycleEntree {
  code: string;
  immatriculation?: string;
  cout_acquisition?: number;
}

/** Un tricycle de la ville de l'agent (sélecteur d'affectation). */
export interface TricycleResume {
  id: string;
  code: string;
  immatriculation: string;
  statut: string;
  disponible: boolean;
  collecteur_attitre: string | null;
}

/** Résultat de création d'un tricycle. */
export interface TricycleResultat {
  id: string;
  code: string;
  statut: string;
}

/** Entrée de création d'un collecteur par l'agent (le créateur fournit le mot de passe). */
export interface CollecteurEntree {
  nom: string;
  telephone: string;
  mot_de_passe: string;
  /** Tricycle à attitrer (facultatif), de la même ville. */
  tricycle_id?: string;
}

/** Résultat de création d'un collecteur. */
export interface CollecteurResultat {
  id: string;
  nom: string;
  telephone: string;
  tricycle_attitre: string | null;
}

/** Paramètres d'interrogation du version-gating au démarrage de l'app. */
export interface VerifierVersionEntree {
  app: "ecocity-personnel" | "ecocity-client";
  plateforme: "android" | "ios" | "web";
  version: string;
}

/** Verdict du serveur : l'app doit-elle (obligatoire) ou peut-elle (recommandee) se mettre à jour. */
export interface VersionGate {
  app: string;
  plateforme: string;
  version_installee: string | null;
  version_minimale: string;
  version_recommandee: string;
  obligatoire: boolean;
  recommandee: boolean;
  a_jour: boolean;
  message: string;
  url_maj: string;
}

/** Une absence signalée par le client (en attente ou appliquée par l'admin). */
export interface AbsenceResume {
  id: string;
  domicile: string;
  debut: string;
  fin: string;
  motif: string;
  confirmee: boolean;
}

/** Signalement d'absence par le client (dates AAAA-MM-JJ). */
export interface SignalementAbsenceEntree {
  domicile_id: string;
  debut: string;
  fin: string;
  motif?: string;
}

/** Auto-inscription d'un client depuis l'app (public). */
export interface InscriptionEntree {
  nom: string;
  telephone: string;
  mot_de_passe: string;
  lat: number;
  lng: number;
  email?: string;
  repere?: string;
  nb_personnes?: number;
  volume?: string;
}

export interface InscriptionResultat {
  domicile_id: string;
  zone: string | null;
  hors_zone: boolean;
  statut: string;
}


// --- Gaz (/api/v1/moi/gaz/ et /api/v1/livreur/) ------------------------------

export type FormatBouteille = "6kg" | "12.5kg" | "38kg";

/** Prix disponible d'un format dans la ville (écran de commande client). */
export interface PrixFormatGaz {
  format: FormatBouteille;
  format_libelle: string;
  prix_unitaire: number;
}

/** Entrée d'une commande de gaz (client). Toute commande se règle **à la livraison**. */
export interface CommandeGazEntree {
  domicile_id: string;
  format: FormatBouteille;
  quantite?: number;
  /** @deprecated ignoré : plus de prépaiement Mobile Money pour le gaz. */
  operateur?: Operateur;
}

/** Commande de gaz vue par le client. */
export interface CommandeGazResume {
  id: string;
  /** Domicile concerné (pour savoir si une commande est déjà en cours pour ce domicile). */
  domicile_id: string;
  format: FormatBouteille;
  format_libelle: string;
  quantite: number;
  montant: number;
  /** Prix du gaz seul (hors frais de livraison). */
  prix_gaz: number;
  /** Frais de livraison facturés (0 si offerts). */
  frais_livraison: number;
  /** Vrai si les frais de livraison ont été offerts (1re livraison d'un client prépayé). */
  livraison_offerte: boolean;
  /** Vrai si la livraison est un échange vide↔pleine (dès la 2e commande). */
  avec_echange: boolean;
  reglement: "prepaye_mm" | "a_la_livraison";
  reglement_libelle: string;
  statut: string;
  statut_libelle: string;
  depot: string | null;
  paiement_reference: string | null;
  cree_le: string;
  livree_le: string | null;
}

/** Commande vue par le livreur : avec position GPS du domicile pour naviguer. */
export interface CommandeGazLivreur extends CommandeGazResume {
  client: string;
  domicile: string;
  lat: number;
  lng: number;
  precision_gps: number | null;
  depot_id: string | null;
  /** Montant à encaisser en espèces à la livraison (0 si prépayée). */
  a_encaisser: number;
  /** Commande assignée au livreur courant (pilote prendre → enlever → livrer). */
  a_moi: boolean;
}

/** Dépôt partenaire (carte du livreur). */
export interface DepotGaz {
  id: string;
  nom: string;
  adresse: string;
  telephone: string;
  lat: number;
  lng: number;
  stocks: { format: FormatBouteille; format_libelle: string; quantite: number; prix_unitaire: number }[];
}
