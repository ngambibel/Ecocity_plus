import { ApiError, ErreurReseau, type Tournee } from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonInput,
  IonItem,
  IonList,
  IonNote,
  IonModal,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { useState } from "react";

import { effacerPrise, lirePrise } from "../data/service";
import { useAuth } from "../state/AuthContext";
import { useSync } from "../state/SyncContext";

interface Props {
  tournee: Tournee;
  ouvert: boolean;
  onFermer: () => void;
  onFait: () => void;
}

export function ClotureModal({ tournee, ouvert, onFermer, onFait }: Props) {
  const { client } = useAuth();
  const { enAttente } = useSync();
  const [km, setKm] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function cloturer() {
    setErreur(null);
    setEnCours(true);
    try {
      const prise = await lirePrise(tournee.tournee_id);
      if (!prise) {
        setErreur("Prise de service introuvable sur cet appareil.");
        return;
      }
      await client.cloturerService({ prise, km_arrivee: Number(km) });
      await effacerPrise(tournee.tournee_id);
      onFait();
    } catch (err) {
      if (err instanceof ErreurReseau) {
        setErreur("Réseau requis pour clôturer (au dépôt).");
      } else if (err instanceof ApiError) {
        setErreur(err.message);
      } else {
        setErreur("Clôture impossible.");
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <IonModal isOpen={ouvert} onDidDismiss={onFermer}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Clôturer — {tournee.zone}</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={onFermer}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent>
        <div className="ion-padding">
          <IonNote color="warning">
            Les arrêts non visités seront comptés « manqués ».
          </IonNote>
        </div>
        {enAttente > 0 && (
          <IonNote color="warning" style={{ display: "block", padding: "0 16px" }}>
            {enAttente} validation(s) encore en file : synchronise avant de clôturer.
          </IonNote>
        )}
        <IonList inset>
          <IonItem>
            <IonInput
              label="Kilométrage à l'arrivée"
              labelPlacement="stacked"
              type="number"
              inputmode="numeric"
              value={km}
              onIonInput={(e) => setKm(e.detail.value ?? "")}
            />
          </IonItem>
        </IonList>
        {erreur && (
          <IonNote color="danger" style={{ display: "block", padding: "4px 16px" }}>
            {erreur}
          </IonNote>
        )}
        <div className="ion-padding">
          <IonButton
            expand="block"
            color="danger"
            disabled={km === "" || Number(km) < 0 || enCours}
            onClick={() => void cloturer()}
          >
            {enCours ? "Clôture…" : "Clôturer la tournée"}
          </IonButton>
        </div>
      </IonContent>
    </IonModal>
  );
}
