import { type PaiementResume } from "@ecocity/api-client";
import {
  IonBadge,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonNote,
  IonPage,
  IonRefresher,
  IonRefresherContent,
  IonSpinner,
  IonTitle,
  IonToolbar,
  type RefresherCustomEvent,
} from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

const COULEUR: Record<string, string> = { confirme: "success", echoue: "danger", en_attente: "warning" };

export function HistoriquePage() {
  const { client } = useAuth();
  const [paiements, setPaiements] = useState<PaiementResume[]>([]);
  const [chargement, setChargement] = useState(true);

  const charger = useCallback(async () => {
    try {
      setPaiements(await client.historiquePaiements());
    } catch {
      setPaiements([]);
    } finally {
      setChargement(false);
    }
  }, [client]);

  useEffect(() => {
    void charger();
  }, [charger]);

  async function rafraichir(e: RefresherCustomEvent) {
    await charger();
    await e.detail.complete();
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar><IonTitle>Mes paiements</IonTitle></IonToolbar>
      </IonHeader>
      <IonContent>
        <IonRefresher slot="fixed" onIonRefresh={rafraichir}><IonRefresherContent /></IonRefresher>
        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
        ) : (
          <IonList inset>
            {paiements.length === 0 ? (
              <IonItem><IonNote>Aucun paiement.</IonNote></IonItem>
            ) : (
              paiements.map((p) => (
                <IonItem key={p.reference}>
                  <IonLabel>
                    <h2>{p.montant} FCFA · {p.duree_mois} mois</h2>
                    <p>{p.date?.slice(0, 10)} · {p.moyen}{p.operateur ? ` (${p.operateur})` : ""}</p>
                  </IonLabel>
                  <IonBadge slot="end" color={COULEUR[p.statut] ?? "medium"}>{p.statut}</IonBadge>
                </IonItem>
              ))
            )}
          </IonList>
        )}
      </IonContent>
    </IonPage>
  );
}
