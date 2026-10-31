import {
  type Arret,
  nouvelIdentifiant,
  type StatutPassage,
} from "@ecocity/api-client";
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
  IonRadio,
  IonRadioGroup,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { cameraOutline, qrCodeOutline, warningOutline } from "ionicons/icons";
import { useState } from "react";

import { positionActuelle } from "../native/geo";
import { prendrePhoto } from "../native/photo";
import { ScanIndisponible, scannerQr } from "../native/qr";
import { useSync } from "../state/SyncContext";

type Vue = "menu" | "qr-manuel" | "incident";

/** Motifs d'incident (hors validation), alignés sur StatutPassage du serveur. */
const MOTIFS: { valeur: Exclude<StatutPassage, "collecte">; libelle: string }[] = [
  { valeur: "client_absent", libelle: "Client absent / poubelle absente" },
  { valeur: "acces_impossible", libelle: "Accès impossible" },
  { valeur: "refus", libelle: "Refus du client" },
];

interface Props {
  arret: Arret | null;
  onFermer: () => void;
}

export function ArretModal({ arret, onFermer }: Props) {
  const { enfilerPassage, enfilerIncident } = useSync();
  const [vue, setVue] = useState<Vue>("menu");
  const [jetonManuel, setJetonManuel] = useState("");
  const [motif, setMotif] = useState<Exclude<StatutPassage, "collecte">>("client_absent");
  const [erreur, setErreur] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);

  function reinitialiser() {
    setVue("menu");
    setJetonManuel("");
    setMotif("client_absent");
    setErreur(null);
    setOccupe(false);
  }

  function fermer() {
    reinitialiser();
    onFermer();
  }

  if (!arret) return <IonModal isOpen={false} />;
  const meta = { collecte_id: arret.collecte_id, libelle: arret.client };

  async function avecPosition<T>(suite: (pos: Awaited<ReturnType<typeof positionActuelle>>) => Promise<T>) {
    setErreur(null);
    setOccupe(true);
    try {
      const pos = await positionActuelle();
      return await suite(pos);
    } catch {
      setErreur("Position GPS indisponible — active la localisation.");
      return undefined;
    } finally {
      setOccupe(false);
    }
  }

  async function validerParJeton(jeton: string) {
    await avecPosition(async (pos) => {
      await enfilerPassage(
        {
          jeton,
          identifiant: nouvelIdentifiant(),
          horodatage: new Date().toISOString(),
          lat: pos.lat,
          lng: pos.lng,
          precision: pos.precision,
          methode: "qr",
        },
        meta,
      );
      fermer();
    });
  }

  async function scanner() {
    setErreur(null);
    try {
      const jeton = await scannerQr();
      if (jeton) await validerParJeton(jeton);
      else setErreur("Aucun QR détecté, réessaie.");
    } catch (e) {
      if (e instanceof ScanIndisponible) setVue("qr-manuel");
      else setErreur("Scan impossible.");
    }
  }

  async function validerParPhoto() {
    const photo = await prendrePhoto();
    if (!photo) return; // annulé
    await avecPosition(async (pos) => {
      await enfilerPassage(
        {
          collecte: arret!.collecte_id,
          identifiant: nouvelIdentifiant(),
          horodatage: new Date().toISOString(),
          lat: pos.lat,
          lng: pos.lng,
          precision: pos.precision,
          methode: "photo",
          photo,
        },
        meta,
      );
      fermer();
    });
  }

  async function declarerIncident() {
    const photo = await prendrePhoto();
    if (!photo) {
      setErreur("La photo est obligatoire pour déclarer un incident.");
      return;
    }
    await avecPosition(async (pos) => {
      await enfilerIncident(
        {
          collecte: arret!.collecte_id,
          identifiant: nouvelIdentifiant(),
          horodatage: new Date().toISOString(),
          lat: pos.lat,
          lng: pos.lng,
          precision: pos.precision,
          statut: motif,
          photo,
        },
        meta,
      );
      fermer();
    });
  }

  return (
    <IonModal isOpen={arret !== null} onDidDismiss={fermer}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>
            {arret.ordre}. {arret.client}
          </IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={fermer}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonNote style={{ display: "block", marginBottom: 12 }}>
          {arret.repere} · {arret.volume}
        </IonNote>

        {occupe && (
          <div style={{ textAlign: "center", margin: "12px 0" }}>
            <IonSpinner name="crescent" /> <span>Localisation…</span>
          </div>
        )}
        {erreur && (
          <IonNote color="danger" style={{ display: "block", marginBottom: 12 }}>
            {erreur}
          </IonNote>
        )}

        {vue === "menu" && (
          <>
            <IonButton expand="block" disabled={occupe} onClick={() => void scanner()}>
              <IonIcon slot="start" icon={qrCodeOutline} />
              Valider en scannant le QR
            </IonButton>
            <IonButton
              expand="block"
              fill="outline"
              disabled={occupe}
              onClick={() => void validerParPhoto()}
            >
              <IonIcon slot="start" icon={cameraOutline} />
              Valider par photo
            </IonButton>
            <IonButton
              expand="block"
              color="danger"
              fill="outline"
              disabled={occupe}
              onClick={() => setVue("incident")}
            >
              <IonIcon slot="start" icon={warningOutline} />
              Déclarer un incident
            </IonButton>
          </>
        )}

        {vue === "qr-manuel" && (
          <>
            <IonNote style={{ display: "block", marginBottom: 8 }}>
              Scanner indisponible — saisis le jeton imprimé sous le QR.
            </IonNote>
            <IonList inset>
              <IonItem>
                <IonInput
                  label="Jeton QR"
                  labelPlacement="stacked"
                  value={jetonManuel}
                  onIonInput={(e) => setJetonManuel(e.detail.value ?? "")}
                />
              </IonItem>
            </IonList>
            <IonButton
              expand="block"
              disabled={!jetonManuel || occupe}
              onClick={() => void validerParJeton(jetonManuel.trim())}
            >
              Valider
            </IonButton>
            <IonButton expand="block" fill="clear" onClick={() => setVue("menu")}>
              Retour
            </IonButton>
          </>
        )}

        {vue === "incident" && (
          <>
            <IonRadioGroup value={motif} onIonChange={(e) => setMotif(e.detail.value)}>
              <IonList inset>
                {MOTIFS.map((m) => (
                  <IonItem key={m.valeur}>
                    <IonRadio value={m.valeur}>
                      <IonLabel>{m.libelle}</IonLabel>
                    </IonRadio>
                  </IonItem>
                ))}
              </IonList>
            </IonRadioGroup>
            <IonButton
              expand="block"
              color="danger"
              disabled={occupe}
              onClick={() => void declarerIncident()}
            >
              <IonIcon slot="start" icon={cameraOutline} />
              Photographier et déclarer
            </IonButton>
            <IonButton expand="block" fill="clear" onClick={() => setVue("menu")}>
              Retour
            </IonButton>
          </>
        )}
      </IonContent>
    </IonModal>
  );
}
