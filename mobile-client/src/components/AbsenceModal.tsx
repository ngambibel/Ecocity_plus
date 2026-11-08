import { ApiError, ErreurReseau } from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonInput,
  IonItem,
  IonLabel,
  IonList,
  IonNote,
  IonModal,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle } from "ionicons/icons";
import { useCallback, useState } from "react";

import { useAuth } from "../state/AuthContext";

export interface CibleAbsence {
  domicile_id: string;
  repere: string;
}

type Phase = "saisie" | "envoye";

export function AbsenceModal({
  cible,
  onFermer,
}: {
  cible: CibleAbsence | null;
  onFermer: (signale: boolean) => void;
}) {
  const { client } = useAuth();
  const [phase, setPhase] = useState<Phase>("saisie");
  const [debut, setDebut] = useState("");
  const [fin, setFin] = useState("");
  const [motif, setMotif] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [envoi, setEnvoi] = useState(false);

  const reinit = useCallback(() => {
    setPhase("saisie");
    setDebut("");
    setFin("");
    setMotif("");
    setErreur(null);
    setEnvoi(false);
  }, []);

  if (!cible) return <IonModal isOpen={false} />;

  const datesValides = Boolean(debut) && Boolean(fin) && debut <= fin;

  async function envoyer() {
    setErreur(null);
    if (!datesValides) {
      setErreur("La fin de l'absence doit être après son début.");
      return;
    }
    setEnvoi(true);
    try {
      await client.signalerAbsence({ domicile_id: cible!.domicile_id, debut, fin, motif: motif.trim() });
      setPhase("envoye");
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Envoi impossible.");
    } finally {
      setEnvoi(false);
    }
  }

  function fermer(signale: boolean) {
    reinit();
    onFermer(signale);
  }

  return (
    <IonModal isOpen={cible !== null} onDidDismiss={() => fermer(phase === "envoye")}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Signaler une absence</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={() => fermer(phase === "envoye")}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonNote style={{ display: "block", marginBottom: 12 }}>{cible.repere || "Mon domicile"}</IonNote>

        {phase === "saisie" && (
          <>
            <IonText>
              <p style={{ marginTop: 0, opacity: 0.75 }}>
                Indiquez vos dates d'absence : nos équipes retireront les collectes de cette période
                (et les compenseront si votre offre le prévoit).
              </p>
            </IonText>
            <IonList inset>
              <IonItem>
                <IonLabel position="stacked">Début</IonLabel>
                <IonInput type="date" value={debut} onIonInput={(e) => setDebut(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonLabel position="stacked">Fin</IonLabel>
                <IonInput type="date" value={fin} onIonInput={(e) => setFin(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonLabel position="stacked">Motif (facultatif)</IonLabel>
                <IonInput value={motif} placeholder="Voyage, déplacement…" onIonInput={(e) => setMotif(e.detail.value ?? "")} />
              </IonItem>
            </IonList>

            {erreur && <IonNote color="danger" style={{ display: "block" }}>{erreur}</IonNote>}
            <IonButton expand="block" disabled={!datesValides || envoi} onClick={() => void envoyer()}>
              {envoi ? "Envoi…" : "Signaler"}
            </IonButton>
          </>
        )}

        {phase === "envoye" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>Absence signalée</h2></IonText>
            <IonNote>Nos équipes la prendront en compte. Vous pouvez la suivre dans votre profil.</IonNote>
            <div className="ion-padding">
              <IonButton expand="block" onClick={() => fermer(true)}>Terminer</IonButton>
            </div>
          </div>
        )}
      </IonContent>
    </IonModal>
  );
}
