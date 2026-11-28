/**
 * Client HTTP de l'API terrain EcoCity.
 *
 * - Authentification JWT (SimpleJWT) : `obtenirJetons`, puis rafraîchissement
 *   automatique une fois sur un 401 avant d'abandonner.
 * - Traduit `{code, message}` en {@link ApiError} ; l'absence de réponse en
 *   {@link ErreurReseau} (hors ligne), que la file de synchro sait rejouer.
 * - Le jeton `access` est gardé en mémoire ; sa persistance (Preferences, etc.)
 *   est du ressort de l'appelant via {@link EcoCityClient.jetons}.
 */
import { ApiError, ErreurReseau } from "./errors";
import type {
  AbsenceResume,
  ChoixAbsence,
  CloturerServiceEntree,
  CollecteurEntree,
  CollecteurResultat,
  CommandeGazEntree,
  CommandeGazLivreur,
  CommandeGazResume,
  DecisionAbsence,
  DepotGaz,
  DomicileRenouvellement,
  DomicileResume,
  EnrolementEntree,
  EnrolementResultat,
  IncidentEntree,
  InscriptionEntree,
  InscriptionResultat,
  IncidentResultat,
  JetonsAuth,
  PaiementResume,
  PassageResultat,
  PrixFormatGaz,
  PriseServiceEntree,
  ProgrammeDomicile,
  RenouvellementEntree,
  RenouvellementResultat,
  SignalementAbsenceEntree,
  Tournee,
  TricycleEntree,
  TricycleResultat,
  TricycleResume,
  VerifierVersionEntree,
  VersionGate,
  ValiderPassageEntree,
} from "./types";

export type Fetch = typeof fetch;

export interface OptionsClient {
  /** URL de base, ex. `https://api.ecocity.cm` (sans `/api/v1`). */
  baseUrl: string;
  /** Jetons initiaux (restaurés du stockage) si déjà connecté. */
  jetons?: JetonsAuth;
  /** `fetch` injectable (tests, Capacitor). Défaut : `globalThis.fetch`. */
  fetchImpl?: Fetch;
  /** Appelé quand les jetons changent (connexion, rafraîchissement) pour persistance. */
  onJetons?: (jetons: JetonsAuth | null) => void;
}

interface OptionsRequete {
  methode?: "GET" | "POST";
  corps?: unknown;
  auth?: boolean;
  /** En-tête `Idempotency-Key` pour les écritures rejouables (synchro hors ligne). */
  idempotencyKey?: string;
  /** Interne : empêche une seconde tentative de rafraîchissement. */
  _reessai?: boolean;
}

export class EcoCityClient {
  private readonly baseUrl: string;
  private readonly fetchImpl: Fetch;
  private readonly onJetons?: (jetons: JetonsAuth | null) => void;
  private _jetons: JetonsAuth | null;

  constructor(opts: OptionsClient) {
    this.baseUrl = opts.baseUrl.replace(/\/+$/, "");
    this.fetchImpl = opts.fetchImpl ?? globalThis.fetch?.bind(globalThis);
    if (!this.fetchImpl) {
      throw new Error("Aucune implémentation fetch disponible (passer fetchImpl).");
    }
    this.onJetons = opts.onJetons;
    this._jetons = opts.jetons ?? null;
  }

  /** Jetons courants (null si déconnecté). */
  get jetons(): JetonsAuth | null {
    return this._jetons;
  }

  get estConnecte(): boolean {
    return this._jetons !== null;
  }

  private majJetons(jetons: JetonsAuth | null): void {
    this._jetons = jetons;
    this.onJetons?.(jetons);
  }

  /**
   * Réinjecte des jetons déjà persistés (restauration au démarrage) sans
   * redéclencher `onJetons` : c'est une restauration, pas un changement d'état.
   */
  restaurer(jetons: JetonsAuth | null): void {
    this._jetons = jetons;
  }

  private async requete<T>(chemin: string, opts: OptionsRequete = {}): Promise<T> {
    const entetes: Record<string, string> = { Accept: "application/json" };
    if (opts.corps !== undefined) entetes["Content-Type"] = "application/json";
    if (opts.idempotencyKey) entetes["Idempotency-Key"] = opts.idempotencyKey;
    if (opts.auth !== false && this._jetons) {
      entetes["Authorization"] = `Bearer ${this._jetons.access}`;
    }

    let reponse: Response;
    try {
      reponse = await this.fetchImpl(`${this.baseUrl}${chemin}`, {
        method: opts.methode ?? "GET",
        headers: entetes,
        body: opts.corps !== undefined ? JSON.stringify(opts.corps) : undefined,
      });
    } catch (cause) {
      throw new ErreurReseau("Réseau indisponible.", cause);
    }

    // Rafraîchissement unique et transparent sur expiration du jeton d'accès.
    if (reponse.status === 401 && opts.auth !== false && !opts._reessai && this._jetons?.refresh) {
      if (await this.rafraichir()) {
        return this.requete<T>(chemin, { ...opts, _reessai: true });
      }
    }

    if (!reponse.ok) {
      throw await this.erreurDepuisReponse(reponse);
    }

    if (reponse.status === 204) return undefined as T;
    const texte = await reponse.text();
    return (texte ? JSON.parse(texte) : undefined) as T;
  }

  private async erreurDepuisReponse(reponse: Response): Promise<ApiError> {
    let corps: unknown;
    try {
      corps = await reponse.json();
    } catch {
      corps = undefined;
    }
    const o = (corps ?? {}) as Record<string, unknown>;
    const code = typeof o.code === "string" ? o.code : `http_${reponse.status}`;
    const message =
      typeof o.message === "string" ? o.message : reponse.statusText || "Erreur serveur.";
    return new ApiError(reponse.status, code, message, corps);
  }

  // --- Authentification ----------------------------------------------------

  /** Connexion par téléphone (E.164) + mot de passe → jetons JWT. */
  async obtenirJetons(telephone: string, motDePasse: string): Promise<JetonsAuth> {
    const jetons = await this.requete<JetonsAuth>("/api/v1/auth/token/", {
      methode: "POST",
      corps: { telephone, password: motDePasse },
      auth: false,
    });
    this.majJetons(jetons);
    return jetons;
  }

  /** Rafraîchit le jeton d'accès ; renvoie `false` si le refresh est invalide. */
  async rafraichir(): Promise<boolean> {
    if (!this._jetons?.refresh) return false;
    try {
      const { access } = await this.requete<{ access: string }>(
        "/api/v1/auth/token/rafraichir/",
        { methode: "POST", corps: { refresh: this._jetons.refresh }, auth: false, _reessai: true },
      );
      this.majJetons({ access, refresh: this._jetons.refresh });
      return true;
    } catch (e) {
      if (e instanceof ApiError && e.estDefinitive) this.majJetons(null);
      return false;
    }
  }

  deconnecter(): void {
    this.majJetons(null);
  }

  /**
   * Télécharge un binaire authentifié (ex. PDF) en `ArrayBuffer`.
   * Rafraîchit le jeton une fois sur 401, comme les requêtes JSON.
   */
  async telechargerBinaire(chemin: string, _reessai = false): Promise<ArrayBuffer> {
    const entetes: Record<string, string> = {};
    if (this._jetons) entetes["Authorization"] = `Bearer ${this._jetons.access}`;
    let reponse: Response;
    try {
      reponse = await this.fetchImpl(`${this.baseUrl}${chemin}`, { headers: entetes });
    } catch (cause) {
      throw new ErreurReseau("Réseau indisponible.", cause);
    }
    if (reponse.status === 401 && !_reessai && this._jetons?.refresh) {
      if (await this.rafraichir()) return this.telechargerBinaire(chemin, true);
    }
    if (!reponse.ok) throw await this.erreurDepuisReponse(reponse);
    return reponse.arrayBuffer();
  }

  /** Enregistre le jeton push FCM de l'appareil courant (après connexion / rotation). */
  enregistrerAppareil(e: {
    identifiant_appareil: string;
    jeton_fcm: string;
    plateforme: "android" | "ios" | "web";
  }): Promise<{ appareil_id: string; actif: boolean }> {
    return this.requete("/api/v1/appareils/", { methode: "POST", corps: e });
  }

  /**
   * Auto-inscription publique d'un client (compte + domicile prospect).
   * Ne connecte pas : l'appelant enchaîne `obtenirJetons` avec les mêmes identifiants.
   */
  inscrire(e: InscriptionEntree): Promise<InscriptionResultat> {
    return this.requete<InscriptionResultat>("/api/v1/moi/inscription/", {
      methode: "POST",
      corps: e,
      auth: false,
    });
  }

  // --- Version-gating (public, au démarrage) -------------------------------

  /** Demande au serveur si l'app doit (obligatoire) ou peut (recommandee) se mettre à jour. */
  verifierVersion(e: VerifierVersionEntree): Promise<VersionGate> {
    const q = new URLSearchParams({ app: e.app, plateforme: e.plateforme, version: e.version });
    return this.requete<VersionGate>(`/api/v1/app/version/?${q.toString()}`, { auth: false });
  }

  // --- Collecteur ----------------------------------------------------------

  /** La/les tournée(s) du jour (ou d'une date donnée) — sans montants. */
  maTournee(date?: string): Promise<Tournee[]> {
    const q = date ? `?date=${encodeURIComponent(date)}` : "";
    return this.requete<Tournee[]>(`/api/v1/ma-tournee/${q}`);
  }

  /** Valide un passage (scan QR ou id de collecte). Idempotent via `identifiant`. */
  validerPassage(e: ValiderPassageEntree): Promise<PassageResultat> {
    return this.requete<PassageResultat>("/api/v1/passages/", {
      methode: "POST",
      corps: e,
      idempotencyKey: e.identifiant,
    });
  }

  /** Déclare un incident (photo obligatoire). */
  declarerIncident(e: IncidentEntree): Promise<IncidentResultat> {
    return this.requete<IncidentResultat>("/api/v1/incidents/", {
      methode: "POST",
      corps: e,
      idempotencyKey: e.identifiant,
    });
  }

  /** Prise de service ; un point rouge de la check-list bloque le départ (409). */
  prendreService(e: PriseServiceEntree): Promise<{ prise_id: string }> {
    return this.requete("/api/v1/prise-service/", { methode: "POST", corps: e });
  }

  /** Clôture ; renvoie le nombre d'arrêts non visités passés en « manquée ». */
  cloturerService(e: CloturerServiceEntree): Promise<{ manquees: number }> {
    return this.requete("/api/v1/cloturer-service/", { methode: "POST", corps: e });
  }

  // --- Superviseur ---------------------------------------------------------

  /** File des décisions d'absence en attente. */
  decisionsAbsence(): Promise<DecisionAbsence[]> {
    return this.requete<DecisionAbsence[]>("/api/v1/decisions-absence/");
  }

  /** Tranche une décision d'absence. */
  deciderAbsence(
    id: string,
    choix: ChoixAbsence,
    commentaire = "",
  ): Promise<{ decision_id: string; choix: string }> {
    return this.requete(`/api/v1/decisions-absence/${id}/decider/`, {
      methode: "POST",
      corps: { choix, commentaire },
    });
  }

  // --- Compte client (/api/v1/moi/) ----------------------------------------

  /** Le numéro du compte est-il vérifié ? (sinon aucune donnée client n'est visible) */
  async telephoneVerifie(): Promise<boolean> {
    return (await this.requete<{ verifie: boolean }>("/api/v1/moi/telephone/")).verifie;
  }

  /** Demande l'envoi d'un code WhatsApp au numéro du compte. */
  async envoyerCodeTelephone(): Promise<void> {
    await this.requete("/api/v1/moi/telephone/code/", { methode: "POST", corps: {} });
  }

  /** Confirme le numéro avec le code reçu. */
  async verifierTelephone(code: string): Promise<void> {
    await this.requete("/api/v1/moi/telephone/verifier/", { methode: "POST", corps: { code } });
  }


  /** Résout un QR scanné vers un domicile du compte (pour renouveler). */
  resoudreQr(jeton: string): Promise<DomicileRenouvellement> {
    return this.requete<DomicileRenouvellement>("/api/v1/moi/qr/resoudre/", {
      methode: "POST",
      corps: { jeton },
    });
  }

  /** Mes domiciles (statut + fin d'abonnement). */
  mesDomiciles(): Promise<DomicileResume[]> {
    return this.requete<DomicileResume[]>("/api/v1/moi/domiciles/");
  }

  /** Programme (collectes à venir) d'un de mes domiciles. */
  programmeDomicile(domicileId: string): Promise<ProgrammeDomicile> {
    return this.requete<ProgrammeDomicile>(`/api/v1/moi/domiciles/${domicileId}/programme/`);
  }

  /** Historique de mes paiements. */
  historiquePaiements(): Promise<PaiementResume[]> {
    return this.requete<PaiementResume[]>("/api/v1/moi/paiements/");
  }

  /** Statut d'un paiement (écran d'attente), par sa référence interne. */
  statutPaiement(reference: string): Promise<PaiementResume> {
    return this.requete<PaiementResume>(`/api/v1/moi/paiements/${encodeURIComponent(reference)}/`);
  }

  /** Mes absences signalées (en attente ou déjà appliquées par l'admin). */
  mesAbsences(): Promise<AbsenceResume[]> {
    return this.requete<AbsenceResume[]>("/api/v1/moi/absences/");
  }

  /** Signale une absence sur un de mes domiciles (traitée ensuite par l'admin). */
  signalerAbsence(e: SignalementAbsenceEntree): Promise<{ id: string; statut: string }> {
    return this.requete<{ id: string; statut: string }>("/api/v1/moi/absences/", {
      methode: "POST",
      corps: e,
    });
  }

  /** Initie un renouvellement Mobile Money (montant calculé serveur). */
  renouveler(e: RenouvellementEntree): Promise<RenouvellementResultat> {
    return this.requete<RenouvellementResultat>("/api/v1/moi/renouveler/", {
      methode: "POST",
      corps: e,
    });
  }

  // --- Agent commercial (/api/v1/agent/) -----------------------------------

  /** Enrôle un domicile sur le terrain (GPS < 15 m) et lui attribue un QR. */
  enrolerDomicile(e: EnrolementEntree): Promise<EnrolementResultat> {
    return this.requete<EnrolementResultat>("/api/v1/agent/enroler/", {
      methode: "POST",
      corps: e,
    });
  }

  /**
   * Télécharge la fiche PDF du QR d'un domicile enrôlé (même rendu que le dashboard).
   * Renvoie les octets du PDF (`ArrayBuffer`) ; l'appelant l'enregistre/partage.
   */
  telechargerQrPdfDomicile(domicileId: string): Promise<ArrayBuffer> {
    return this.telechargerBinaire(`/api/v1/agent/domiciles/${domicileId}/qr.pdf`);
  }

  /** Liste les tricycles de la ville de l'agent (sélecteur d'affectation). */
  listerTricycles(): Promise<TricycleResume[]> {
    return this.requete<TricycleResume[]>("/api/v1/agent/tricycles/");
  }

  /** Ajoute un tricycle dans la ville de l'agent (ville forcée côté serveur). */
  creerTricycle(e: TricycleEntree): Promise<TricycleResultat> {
    return this.requete<TricycleResultat>("/api/v1/agent/tricycles/", {
      methode: "POST",
      corps: e,
    });
  }

  /** Ajoute un collecteur dans la ville de l'agent (+ tricycle attitré optionnel). */
  creerCollecteur(e: CollecteurEntree): Promise<CollecteurResultat> {
    return this.requete<CollecteurResultat>("/api/v1/agent/collecteurs/", {
      methode: "POST",
      corps: e,
    });
  }

  // --- Gaz, côté client (/api/v1/moi/gaz/) ---------------------------------

  /** Formats et prix de gaz disponibles dans la ville du domicile. */
  stockGaz(domicileId: string): Promise<PrixFormatGaz[]> {
    return this.requete<PrixFormatGaz[]>(
      `/api/v1/moi/gaz/stock/?domicile_id=${encodeURIComponent(domicileId)}`,
    );
  }

  /** Mes commandes de gaz (récentes d'abord). */
  mesCommandesGaz(): Promise<CommandeGazResume[]> {
    return this.requete<CommandeGazResume[]>("/api/v1/moi/gaz/commandes/");
  }

  /**
   * Passe une commande de gaz. La 1re commande de la période d'abonnement est prépayée par
   * Mobile Money (`operateur` requis, `paiement` renvoyé) ; les suivantes se règlent en espèces
   * à la livraison.
   */
  commanderGaz(e: CommandeGazEntree): Promise<CommandeGazResume> {
    return this.requete<CommandeGazResume>("/api/v1/moi/gaz/commandes/", {
      methode: "POST",
      corps: e,
    });
  }

  // --- Gaz, côté livreur (/api/v1/livreur/) --------------------------------

  /** File des commandes à traiter (triée par proximité si position fournie). */
  commandesLivreur(position?: { lat: number; lng: number }): Promise<CommandeGazLivreur[]> {
    const q = position ? `?lat=${position.lat}&lng=${position.lng}` : "";
    return this.requete<CommandeGazLivreur[]>(`/api/v1/livreur/commandes/${q}`);
  }

  /** Dépôts partenaires de la ville (position + stock). */
  depotsLivreur(): Promise<DepotGaz[]> {
    return this.requete<DepotGaz[]>("/api/v1/livreur/depots/");
  }

  /** Le livreur prend une commande de sa file. */
  prendreCommande(id: string): Promise<CommandeGazLivreur> {
    return this.requete<CommandeGazLivreur>(`/api/v1/livreur/commandes/${id}/prendre/`, {
      methode: "POST",
    });
  }

  /** Le livreur enlève la bouteille au dépôt (décrémente le stock). */
  enleverAuDepot(id: string, depotId?: string): Promise<CommandeGazLivreur> {
    return this.requete<CommandeGazLivreur>(`/api/v1/livreur/commandes/${id}/enlever/`, {
      methode: "POST",
      corps: depotId ? { depot_id: depotId } : {},
    });
  }

  /** Le livreur marque la commande livrée (encaisse en espèces si règlement à la livraison). */
  livrerCommande(id: string): Promise<CommandeGazLivreur> {
    return this.requete<CommandeGazLivreur>(`/api/v1/livreur/commandes/${id}/livrer/`, {
      methode: "POST",
    });
  }
}
