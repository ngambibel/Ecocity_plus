/**
 * Contexte de synchronisation : expose la file hors ligne et déclenche son envoi
 * (au montage, au retour du réseau, et à chaque enfilement). Les écrans n'appellent
 * jamais le client directement pour écrire — ils enfilent, la file s'occupe du reste.
 */
import { Network } from "@capacitor/network";
import {
  type IncidentEntree,
  nouvelIdentifiant,
  type ValiderPassageEntree,
} from "@ecocity/api-client";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { FileSynchro, type Operation, type ResultatSynchro } from "../data/syncQueue";
import { useAuth } from "./AuthContext";

interface MetaOperation {
  collecte_id: string;
  libelle: string;
}

interface SyncValeur {
  operations: Operation[];
  enAttente: number;
  echecs: number;
  enCours: boolean;
  enfilerPassage: (payload: ValiderPassageEntree, meta: MetaOperation) => Promise<void>;
  enfilerIncident: (payload: IncidentEntree, meta: MetaOperation) => Promise<void>;
  synchroniser: () => Promise<ResultatSynchro | null>;
  abandonner: (id: string) => Promise<void>;
}

const SyncContext = createContext<SyncValeur | null>(null);

export function SyncProvider({ children }: { children: ReactNode }) {
  const { client, connecte } = useAuth();
  const fileRef = useRef<FileSynchro>();
  if (!fileRef.current) fileRef.current = new FileSynchro();
  const file = fileRef.current;

  const [operations, setOperations] = useState<Operation[]>([]);
  const [enCours, setEnCours] = useState(false);

  const rafraichir = useCallback(() => {
    setOperations(file.liste());
  }, [file]);

  const synchroniser = useCallback(async (): Promise<ResultatSynchro | null> => {
    if (!connecte) return null;
    setEnCours(true);
    try {
      const r = await file.synchroniser(client);
      rafraichir();
      return r;
    } finally {
      setEnCours(false);
    }
  }, [client, connecte, file, rafraichir]);

  // Chargement initial + relance au retour du réseau.
  useEffect(() => {
    let detacher: (() => void) | undefined;
    void (async () => {
      await file.charger();
      rafraichir();
      if (connecte) void synchroniser();
      const h = await Network.addListener("networkStatusChange", (s) => {
        if (s.connected) void synchroniser();
      });
      detacher = () => void h.remove();
    })();
    return () => detacher?.();
  }, [file, connecte, rafraichir, synchroniser]);

  const valeur = useMemo<SyncValeur>(
    () => ({
      operations,
      enAttente: operations.filter((o) => o.statut === "en_attente").length,
      echecs: operations.filter((o) => o.statut === "echec").length,
      enCours,
      enfilerPassage: async (payload, meta) => {
        await file.enfiler({
          id: payload.identifiant,
          type: "passage",
          collecte_id: meta.collecte_id,
          libelle: meta.libelle,
          payload,
        });
        rafraichir();
        void synchroniser();
      },
      enfilerIncident: async (payload, meta) => {
        await file.enfiler({
          id: payload.identifiant,
          type: "incident",
          collecte_id: meta.collecte_id,
          libelle: meta.libelle,
          payload,
        });
        rafraichir();
        void synchroniser();
      },
      synchroniser,
      abandonner: async (id) => {
        await file.abandonner(id);
        rafraichir();
      },
    }),
    [operations, enCours, file, rafraichir, synchroniser],
  );

  return <SyncContext.Provider value={valeur}>{children}</SyncContext.Provider>;
}

export function useSync(): SyncValeur {
  const v = useContext(SyncContext);
  if (!v) throw new Error("useSync doit être utilisé dans <SyncProvider>.");
  return v;
}

/** Ré-export utilitaire pour générer l'identifiant idempotent côté écran. */
export { nouvelIdentifiant };
