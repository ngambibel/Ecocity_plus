import { ApiError, ErreurReseau, type Tournee } from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonCheckbox,
  IonContent,
  IonHeader,
  IonInput,
  IonItem,
  IonLabel,
  IonList,
  IonListHeader,
  IonModal,
  IonNote,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { useState } from "react";

import { enregistrerPrise } from "../data/service";
import { useAuth } from "../state/AuthContext";

/** Points de la check-list véhicule : tous doivent être conformes pour partir (§6). */
const POINTS: { cle: string; libelle: string }[] = [
  { cle: "pneus", libelle: "Pneus en bon état" },
  { cle: "freins", libelle: "Freins opérationnels" },
  { cle: "bache", libelle: "Bâche présente" },
  { cle: "gilet", libelle: "Gilet et gants" },
  { cle: "carburant", libelle: "Carburant suffisant" },
];

interface Props {
  tournee: Tournee;
  ouvert: boolean;
  onFermer: () => void;
  onFait: () => void;
}

export function PriseServiceModal({ tournee, ouvert, onFermer, onFait }: Props) {
  const { client } = useAuth();
  const [coches, setCoches] = useState<Record<string, boolean>>({});
  const [km, setKm] = useState<string>("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  const tousConformes = POINTS.every((p) => coches[p.cle]);
  const kmValide = km !== "" && Number(km) >= 0;

  async function demarrer() {
    setErreur(null);
    setEnCours(true);
    try {
      const checklist = Object.fromEntries(POINTS.map((p) => [p.cle, !!coches[p.cle]]));
      const { prise_id } = await client.prendreService({
        tournee: tournee.tournee_id,
        km_depart: Number(km),
        checklist,
      });
      await enregistrerPrise(tournee.tournee_id, prise_id);
      onFait();
    } catch (err) {
      if (err instanceof ErreurReseau) {
        setErreur("Réseau requis pour la prise de service (au dépôt).");
      } else if (err instanceof ApiError) {
        setErreur(err.message);
      } else {
        setErreur("Prise de service impossible.");
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <IonModal isOpen={ouvert} onDidDismiss={onFermer}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Prise de service — {tournee.zone}</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={onFermer}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent>
        <IonList inset>
          <IonListHeader>
            <IonLabel>Check-list véhicule</IonLabel>
          </IonListHeader>
          {POINTS.map((p) => (
            <IonItem key={p.cle}>
              <IonCheckbox
                checked={!!coches[p.cle]}
                onIonChange={(e) =>
                  setCoches((c) => ({ ...c, [p.cle]: e.detail.checked }))
                }
              >
                {p.libelle}
              </IonCheckbox>
            </IonItem>
          ))}
        </IonList>

        <IonList inset>
          <IonItem>
            <IonInput
              label="Kilométrage au départ"
              labelPlacement="stacked"
              type="number"
              inputmode="numeric"
              value={km}
              onIonInput={(e) => setKm(e.detail.value ?? "")}
            />
          </IonItem>
        </IonList>

        {!tousConformes && (
          <IonNote color="warning" style={{ display: "block", padding: "0 16px" }}>
            Un point non conforme (rouge) bloque le départ.
          </IonNote>
        )}
        {erreur && (
          <IonNote color="danger" style={{ display: "block", padding: "4px 16px" }}>
            {erreur}
          </IonNote>
        )}

        <div className="ion-padding">
          <IonButton
            expand="block"
            disabled={!tousConformes || !kmValide || enCours}
            onClick={() => void demarrer()}
          >
            {enCours ? "Démarrage…" : "Démarrer la tournée"}
          </IonButton>
        </div>
      </IonContent>
    </IonModal>
  );
}
