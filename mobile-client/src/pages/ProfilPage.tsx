import {
  IonButton,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonNote,
  IonPage,
  IonTitle,
  IonToolbar,
} from "@ionic/react";

import { useAuth } from "../state/AuthContext";

export function ProfilPage() {
  const { claims, seDeconnecter } = useAuth();
  const estClient = claims?.role === "client";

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

        <div className="ion-padding">
          <IonButton expand="block" color="danger" fill="outline" onClick={() => void seDeconnecter()}>
            Se déconnecter
          </IonButton>
        </div>
      </IonContent>
    </IonPage>
  );
}
