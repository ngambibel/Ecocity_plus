import {
  ApiError,
  ErreurReseau,
  type CollecteurResultat,
  type TricycleResume,
} from "@ecocity/api-client";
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
  IonSelect,
  IonSelectOption,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle } from "ionicons/icons";
import { useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

export function AjoutCollecteurPage() {
  const { client } = useAuth();
  const [nom, setNom] = useState("");
  const [telephone, setTelephone] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [tricycleId, setTricycleId] = useState<string>("");
  const [tricycles, setTricycles] = useState<TricycleResume[]>([]);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState<CollecteurResultat | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        setTricycles((await client.listerTricycles()).filter((t) => t.collecteur_attitre === null));
      } catch {
        /* liste indisponible (hors ligne) : on crée sans attitrer */
      }
    })();
  }, [client]);

  async function creer() {
    setErreur(null);
    setEnCours(true);
    try {
      const r = await client.creerCollecteur({
        nom: nom.trim(),
        telephone: telephone.trim(),
        mot_de_passe: motDePasse,
        tricycle_id: tricycleId || undefined,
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
    setNom("");
    setTelephone("");
    setMotDePasse("");
    setTricycleId("");
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonButtons slot="start">
            <IonBackButton defaultHref="/enroler" />
          </IonButtons>
          <IonTitle>Ajouter un collecteur</IonTitle>
        </IonToolbar>
      </IonHeader>

      <IonContent className="ion-padding">
        {resultat ? (
          <div style={{ textAlign: "center", marginTop: 32 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>{resultat.nom || resultat.telephone} créé</h2></IonText>
            <IonText>
              <p style={{ opacity: 0.8 }}>
                {resultat.tricycle_attitre
                  ? `Tricycle attitré : ${resultat.tricycle_attitre}`
                  : "Aucun tricycle attitré"}
              </p>
            </IonText>
            <IonNote style={{ display: "block", marginTop: 8, padding: "0 16px" }}>
              Communiquez-lui son téléphone et son mot de passe pour se connecter à l'app.
            </IonNote>
            <div className="ion-padding">
              <IonButton expand="block" onClick={reinit}>Ajouter un autre collecteur</IonButton>
              <IonButton expand="block" fill="outline" routerLink="/enroler">Retour</IonButton>
            </div>
          </div>
        ) : (
          <>
            <IonText>
              <p style={{ margin: "0 0 10px", opacity: 0.7 }}>Le collecteur est créé dans votre ville.</p>
            </IonText>
            <IonList inset>
              <IonItem>
                <IonInput label="Nom" labelPlacement="stacked" value={nom}
                  onIonInput={(e) => setNom(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonInput label="Téléphone (connexion)" labelPlacement="stacked" type="tel"
                  inputmode="tel" placeholder="+2376XXXXXXXX" value={telephone}
                  onIonInput={(e) => setTelephone(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonInput label="Mot de passe" labelPlacement="stacked" type="password"
                  value={motDePasse} onIonInput={(e) => setMotDePasse(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonSelect label="Tricycle attitré (facultatif)" labelPlacement="stacked"
                  value={tricycleId} onIonChange={(e) => setTricycleId(e.detail.value ?? "")}>
                  <IonSelectOption value="">Aucun</IonSelectOption>
                  {tricycles.map((t) => (
                    <IonSelectOption key={t.id} value={t.id}>{t.code}</IonSelectOption>
                  ))}
                </IonSelect>
              </IonItem>
            </IonList>

            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "4px 16px" }}>{erreur}</IonNote>
            )}

            <div className="ion-padding">
              <IonButton expand="block"
                disabled={enCours || !nom.trim() || !telephone.trim() || !motDePasse}
                onClick={() => void creer()}>
                {enCours ? "Création…" : "Créer le collecteur"}
              </IonButton>
            </div>
          </>
        )}
      </IonContent>
    </IonPage>
  );
}
