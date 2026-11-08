import { type AbsenceResume, ApiError } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonListHeader,
  IonNote,
  IonPage,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

export function ProfilPage() {
  const { claims, client, seDeconnecter } = useAuth();
  const estClient = claims?.role === "client";
  const [absences, setAbsences] = useState<AbsenceResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    if (!estClient) {
      setChargement(false);
      return;
    }
    setErreur(null);
    try {
      setAbsences(await client.mesAbsences());
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [client, estClient]);

  useEffect(() => {
    void charger();
  }, [charger]);

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar><IonTitle>Profil</IonTitle></IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonList inset>
          <IonItem>
            <IonLabel>
              <h2>{claims?.nom || "Client"}</h2>
              <p>{claims?.role}</p>
            </IonLabel>
          </IonItem>
        </IonList>

        {!estClient && (
          <IonNote color="warning" style={{ display: "block", padding: "0 16px 12px" }}>
            Ce compte n'est pas un compte client : certaines fonctions peuvent être indisponibles.
          </IonNote>
        )}

        {estClient && (
          <IonList inset>
            <IonListHeader><IonLabel>Mes absences signalées</IonLabel></IonListHeader>
            {chargement ? (
              <div style={{ textAlign: "center", padding: 16 }}><IonSpinner name="crescent" /></div>
            ) : erreur ? (
              <IonItem><IonNote color="danger">{erreur}</IonNote></IonItem>
            ) : absences.length === 0 ? (
              <IonItem><IonNote color="medium">Aucune absence signalée.</IonNote></IonItem>
            ) : (
              absences.map((a) => (
                <IonItem key={a.id}>
                  <IonLabel>
                    <h3>{a.debut} → {a.fin}</h3>
                    {a.motif && <p>{a.motif}</p>}
                  </IonLabel>
                  <IonBadge slot="end" color={a.confirmee ? "success" : "warning"}>
                    {a.confirmee ? "appliquée" : "en attente"}
                  </IonBadge>
                </IonItem>
              ))
            )}
          </IonList>
        )}

        <div className="ion-padding">
          <IonButton expand="block" color="danger" fill="outline" onClick={() => void seDeconnecter()}>
            Se déconnecter
          </IonButton>
        </div>
      </IonContent>
    </IonPage>
  );
}
