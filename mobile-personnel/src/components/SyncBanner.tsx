import { IonButton, IonChip, IonIcon, IonLabel, IonSpinner } from "@ionic/react";
import { cloudDoneOutline, cloudUploadOutline, warningOutline } from "ionicons/icons";

import { useSync } from "../state/SyncContext";

/** Bandeau d'état de la file de synchro : en attente, échecs, bouton de relance. */
export function SyncBanner() {
  const { enAttente, echecs, enCours, synchroniser } = useSync();

  if (enAttente === 0 && echecs === 0 && !enCours) {
    return (
      <IonChip color="success" outline>
        <IonIcon icon={cloudDoneOutline} />
        <IonLabel>Tout est synchronisé</IonLabel>
      </IonChip>
    );
  }

  return (
    <div
      style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}
    >
      {enCours && <IonSpinner name="dots" />}
      {enAttente > 0 && (
        <IonChip color="warning">
          <IonIcon icon={cloudUploadOutline} />
          <IonLabel>{enAttente} en attente</IonLabel>
        </IonChip>
      )}
      {echecs > 0 && (
        <IonChip color="danger">
          <IonIcon icon={warningOutline} />
          <IonLabel>{echecs} en échec</IonLabel>
        </IonChip>
      )}
      <IonButton size="small" fill="outline" onClick={() => void synchroniser()} disabled={enCours}>
        Synchroniser
      </IonButton>
    </div>
  );
}
