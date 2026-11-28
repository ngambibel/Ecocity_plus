import { ApiError, type DepotGaz } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonCard,
  IonCardContent,
  IonCardHeader,
  IonCardSubtitle,
  IonCardTitle,
  IonContent,
  IonHeader,
  IonIcon,
  IonNote,
  IonPage,
  IonRefresher,
  IonRefresherContent,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
  type RefresherCustomEvent,
} from "@ionic/react";
import { callOutline, navigateOutline } from "ionicons/icons";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

export function DepotsPage() {
  const { client } = useAuth();
  const [depots, setDepots] = useState<DepotGaz[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    setErreur(null);
    try {
      setDepots(await client.depotsLivreur());
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Chargement impossible.");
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
        <IonToolbar>
          <IonTitle>Dépôts partenaires</IonTitle>
        </IonToolbar>
      </IonHeader>
      <IonContent>
        <IonRefresher slot="fixed" onIonRefresh={rafraichir}>
          <IonRefresherContent />
        </IonRefresher>

        {erreur && <div className="ion-padding"><IonNote color="danger">{erreur}</IonNote></div>}

        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
        ) : depots.length === 0 ? (
          <div className="ion-padding ion-text-center">
            <IonText color="medium"><p>Aucun dépôt partenaire enregistré.</p></IonText>
          </div>
        ) : (
          depots.map((d) => (
            <IonCard key={d.id}>
              <IonCardHeader>
                {d.adresse && <IonCardSubtitle>{d.adresse}</IonCardSubtitle>}
                <IonCardTitle style={{ fontSize: "1.1rem" }}>{d.nom}</IonCardTitle>
              </IonCardHeader>
              <IonCardContent>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 10 }}>
                  {d.stocks.length === 0
                    ? <IonNote color="warning">Aucun stock</IonNote>
                    : d.stocks.map((s) => (
                        <IonBadge key={s.format} color={s.quantite ? "success" : "medium"}>
                          {s.format_libelle} · {s.quantite}
                        </IonBadge>
                      ))}
                </div>
                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <IonButton size="small" fill="outline"
                    href={`https://www.google.com/maps/dir/?api=1&destination=${d.lat},${d.lng}`} target="_blank">
                    <IonIcon slot="start" icon={navigateOutline} />Itinéraire
                  </IonButton>
                  {d.telephone && (
                    <IonButton size="small" fill="clear" href={`tel:${d.telephone}`}>
                      <IonIcon slot="start" icon={callOutline} />{d.telephone}
                    </IonButton>
                  )}
                </div>
              </IonCardContent>
            </IonCard>
          ))
        )}
      </IonContent>
    </IonPage>
  );
}
