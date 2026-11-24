import { ApiError, ErreurReseau, type TricycleResultat } from "@ecocity/api-client";
import {
  IonBackButton,
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonInput,
  IonItem,
  IonList,
  IonNote,
  IonPage,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle } from "ionicons/icons";
import { useState } from "react";

import { useAuth } from "../state/AuthContext";

export function AjoutTricyclePage() {
  const { client } = useAuth();
  const [code, setCode] = useState("");
  const [immatriculation, setImmatriculation] = useState("");
  const [cout, setCout] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState<TricycleResultat | null>(null);

  async function creer() {
    setErreur(null);
    setEnCours(true);
    try {
      const r = await client.creerTricycle({
        code: code.trim(),
        immatriculation: immatriculation.trim() || undefined,
        cout_acquisition: cout ? Number(cout) : undefined,
      });
      setResultat(r);
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Création impossible.");
    } finally {
      setEnCours(false);
    }
  }

  function reinit() {
    setResultat(null);
    setCode("");
    setImmatriculation("");
    setCout("");
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonButtons slot="start">
            <IonBackButton defaultHref="/enroler" />
          </IonButtons>
          <IonTitle>Ajouter un tricycle</IonTitle>
        </IonToolbar>
      </IonHeader>

      <IonContent className="ion-padding">
        {resultat ? (
          <div style={{ textAlign: "center", marginTop: 32 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>Tricycle {resultat.code} créé</h2></IonText>
            <div className="ion-padding">
              <IonButton expand="block" onClick={reinit}>Ajouter un autre tricycle</IonButton>
              <IonButton expand="block" fill="outline" routerLink="/enroler">Retour</IonButton>
            </div>
          </div>
        ) : (
          <>
            <IonText>
              <p style={{ margin: "0 0 10px", opacity: 0.7 }}>Le tricycle est ajouté dans votre ville.</p>
            </IonText>
            <IonList inset>
              <IonItem>
                <IonInput label="Code" labelPlacement="stacked" value={code}
                  placeholder="TRI-4" onIonInput={(e) => setCode(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonInput label="Immatriculation (facultatif)" labelPlacement="stacked"
                  value={immatriculation} onIonInput={(e) => setImmatriculation(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonInput label="Coût d'acquisition (FCFA, facultatif)" labelPlacement="stacked"
                  type="number" inputmode="numeric" value={cout}
                  onIonInput={(e) => setCout(e.detail.value ?? "")} />
              </IonItem>
            </IonList>

            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "4px 16px" }}>{erreur}</IonNote>
            )}

            <div className="ion-padding">
              <IonButton expand="block" disabled={enCours || !code.trim()} onClick={() => void creer()}>
                {enCours ? "Création…" : "Créer le tricycle"}
              </IonButton>
            </div>
          </>
        )}
      </IonContent>
    </IonPage>
  );
}
