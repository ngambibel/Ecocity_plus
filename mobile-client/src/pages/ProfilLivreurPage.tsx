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

export function ProfilLivreurPage() {
  const { claims, seDeconnecter } = useAuth();
  return (
    <IonPage>
      <IonHeader>
        <IonToolbar><IonTitle>Profil</IonTitle></IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonList inset>
          <IonItem>
            <IonLabel>
              <h2>{claims?.nom || "Livreur"}</h2>
              <IonNote>Livreur de gaz</IonNote>
            </IonLabel>
          </IonItem>
        </IonList>
        <IonButton expand="block" color="danger" fill="outline" onClick={() => void seDeconnecter()}>
          Se déconnecter
        </IonButton>
      </IonContent>
    </IonPage>
  );
}
