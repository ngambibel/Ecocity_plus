/**
 * File de synchronisation **hors ligne** des écritures terrain (passages, incidents).
 *
 * Le collecteur valide ses arrêts même sans réseau : chaque action est enfilée avec un
 * `identifiant` stable (UUID) puis rejouée dans l'ordre dès que le réseau revient. Comme
 * le serveur est idempotent sur cet `identifiant` (`apps/collectes.services`), rejouer la
 * file ne crée jamais de doublon. La file est persistée en Preferences : elle survit à la
 * fermeture de l'app.
 *
 * Politique de traitement :
 * - succès → l'opération quitte la file ;
 * - `ErreurReseau` → on **arrête** et on garde l'ordre (on réessaiera plus tard) ;
 * - erreur serveur 5xx → on garde l'opération et on s'arrête (transitoire) ;
 * - `ApiError` définitive (4xx hors 401) → l'opération passe en **échec** (ne sera plus
 *   rejouée seule) mais reste visible pour le collecteur, et on continue la file.
 */
import {
  ApiError,
  EcoCityClient,
  ErreurReseau,
  type IncidentEntree,
  type ValiderPassageEntree,
} from "@ecocity/api-client";

import { ecrireJson, lireJson } from "./storage";

const CLE_FILE = "ecocity.file-synchro";

export type TypeOperation = "passage" | "incident";
export type StatutOperation = "en_attente" | "echec";

export interface Operation {
  /** Identifiant idempotent (= `payload.identifiant`). */
  id: string;
  type: TypeOperation;
  /** Collecte concernée (affichage optimiste de la liste). */
  collecte_id: string;
  /** Étiquette lisible (client / repère) pour la file. */
  libelle: string;
  cree_le: string;
  tentatives: number;
  statut: StatutOperation;
  erreur?: string;
  payload: ValiderPassageEntree | IncidentEntree;
}

export interface ResultatSynchro {
  envoyes: number;
  echecs: number;
  restants: number;
  /** `true` si la synchro s'est arrêtée faute de réseau. */
  horsLigne: boolean;
}

export class FileSynchro {
  private ops: Operation[] = [];
  private charge = false;

  /** Charge la file persistée (idempotent). */
  async charger(): Promise<void> {
    if (this.charge) return;
    this.ops = await lireJson<Operation[]>(CLE_FILE, []);
    this.charge = true;
  }

  private async persister(): Promise<void> {
    await ecrireJson(CLE_FILE, this.ops);
  }

  /** Copie de la file (ordre d'enfilement). */
  liste(): Operation[] {
    return [...this.ops];
  }

  /** Nombre d'opérations encore à envoyer. */
  get nbEnAttente(): number {
    return this.ops.filter((o) => o.statut === "en_attente").length;
  }

  /** Nombre d'opérations en échec définitif. */
  get nbEchecs(): number {
    return this.ops.filter((o) => o.statut === "echec").length;
  }

  /** Enfile une opération (et persiste). Renvoie l'opération créée. */
  async enfiler(
    entree: Omit<Operation, "cree_le" | "tentatives" | "statut">,
  ): Promise<Operation> {
    await this.charger();
    const op: Operation = {
      ...entree,
      cree_le: new Date().toISOString(),
      tentatives: 0,
      statut: "en_attente",
    };
    this.ops.push(op);
    await this.persister();
    return op;
  }

  /**
   * Rejoue les opérations en attente dans l'ordre. S'arrête au premier obstacle
   * réseau/serveur (en gardant l'ordre), continue après un échec définitif.
   */
  async synchroniser(client: EcoCityClient): Promise<ResultatSynchro> {
    await this.charger();
    let envoyes = 0;
    let horsLigne = false;
    const aRetirer = new Set<string>();

    for (const op of this.ops) {
      if (op.statut !== "en_attente") continue;
      try {
        if (op.type === "passage") {
          await client.validerPassage(op.payload as ValiderPassageEntree);
        } else {
          await client.declarerIncident(op.payload as IncidentEntree);
        }
        aRetirer.add(op.id);
        envoyes += 1;
      } catch (err) {
        op.tentatives += 1;
        if (err instanceof ErreurReseau) {
          horsLigne = true;
          break; // réseau coupé : on garde la file intacte pour plus tard
        }
        if (err instanceof ApiError && err.estDefinitive && !err.estAuth) {
          op.statut = "echec";
          op.erreur = err.message;
          continue; // rejet métier : inutile de rejouer, on passe à la suivante
        }
        // 401 ou 5xx : transitoire (jeton à rafraîchir, serveur momentané) → on retentera.
        break;
      }
    }

    if (aRetirer.size > 0) {
      this.ops = this.ops.filter((o) => !aRetirer.has(o.id));
    }
    await this.persister();
    return { envoyes, echecs: this.nbEchecs, restants: this.nbEnAttente, horsLigne };
  }

  /** Retire une opération en échec (abandon explicite par le collecteur). */
  async abandonner(id: string): Promise<void> {
    await this.charger();
    this.ops = this.ops.filter((o) => o.id !== id);
    await this.persister();
  }
}
