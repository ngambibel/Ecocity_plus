/**
 * Contexte d'authentification de l'app Client : unique `EcoCityClient`, jetons persistés,
 * claims (rôle, nom) exposés. Un compte non-client est accepté techniquement mais l'app
 * l'indique (les écrans supposent le rôle client).
 */
import { EcoCityClient, type JetonsAuth } from "@ecocity/api-client";
import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { API_BASE_URL } from "../config";
import { ecrire, effacer, lire } from "../data/storage";
import { lireClaims, type ClaimsJeton } from "../data/jwt";
import { initialiserPush } from "../native/push";
import { programmerRappelsLocaux } from "../native/rappels";

const CLE_JETONS = "ecocity.client.jetons";

interface AuthValeur {
  pret: boolean;
  connecte: boolean;
  claims: ClaimsJeton | null;
  client: EcoCityClient;
  seConnecter: (telephone: string, motDePasse: string) => Promise<void>;
  seDeconnecter: () => Promise<void>;
}

const AuthContext = createContext<AuthValeur | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [pret, setPret] = useState(false);
  const [claims, setClaims] = useState<ClaimsJeton | null>(null);

  const clientRef = useRef<EcoCityClient>();
  if (!clientRef.current) {
    clientRef.current = new EcoCityClient({
      baseUrl: API_BASE_URL,
      onJetons: (jetons) => {
        if (jetons) void ecrire(CLE_JETONS, JSON.stringify(jetons));
        else void effacer(CLE_JETONS);
        setClaims(jetons ? lireClaims(jetons.access) : null);
      },
    });
  }
  const client = clientRef.current;

  useEffect(() => {
    let annule = false;
    void (async () => {
      const brut = await lire(CLE_JETONS);
      if (!annule && brut) {
        try {
          const jetons = JSON.parse(brut) as JetonsAuth;
          client.restaurer(jetons);
          setClaims(lireClaims(jetons.access));
        } catch {
          /* jetons illisibles */
        }
      }
      if (!annule) setPret(true);
    })();
    return () => {
      annule = true;
    };
  }, [client]);

  // Une fois connecté : enregistre l'appareil pour le push, puis arme le relais local des
  // rappels de réabonnement (notifications sonores hors ligne, même app fermée).
  useEffect(() => {
    if (claims) {
      void initialiserPush(client);
      void programmerRappelsLocaux(client);
    }
  }, [claims, client]);

  const valeur = useMemo<AuthValeur>(
    () => ({
      pret,
      connecte: claims !== null,
      claims,
      client,
      seConnecter: async (telephone, motDePasse) => {
        await client.obtenirJetons(telephone, motDePasse);
      },
      seDeconnecter: async () => {
        client.deconnecter();
      },
    }),
    [pret, claims, client],
  );

  return <AuthContext.Provider value={valeur}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValeur {
  const v = useContext(AuthContext);
  if (!v) throw new Error("useAuth doit être utilisé dans <AuthProvider>.");
  return v;
}
