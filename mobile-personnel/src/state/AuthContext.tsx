/**
 * Contexte d'authentification : détient l'unique `EcoCityClient`, restaure et persiste
 * les jetons via Preferences, et expose les claims (rôle, nom) pour le routage.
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

const CLE_JETONS = "ecocity.jetons";

interface AuthValeur {
  /** `null` pendant la restauration initiale ; sinon l'état de connexion. */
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

  // Client unique, stable sur toute la vie de l'app.
  const clientRef = useRef<EcoCityClient>();
  if (!clientRef.current) {
    clientRef.current = new EcoCityClient({
      baseUrl: API_BASE_URL,
      onJetons: (jetons) => {
        // Persiste à chaque changement (connexion, rafraîchissement, déconnexion).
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
          /* jetons illisibles : on reste déconnecté */
        }
      }
      if (!annule) setPret(true);
    })();
    return () => {
      annule = true;
    };
  }, [client]);

  // Une fois connecté : enregistre l'appareil pour le push (natif seulement).
  useEffect(() => {
    if (claims) void initialiserPush(client);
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
