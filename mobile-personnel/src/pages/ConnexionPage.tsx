import { ApiError, ErreurReseau } from "@ecocity/api-client";
import {
  IonButton,
  IonContent,
  IonInput,
  IonItem,
  IonList,
  IonNote,
  IonPage,
  IonText,
} from "@ionic/react";
import { useState } from "react";

import { useAuth } from "../state/AuthContext";

export function ConnexionPage() {
  const { seConnecter } = useAuth();
  const [telephone, setTelephone] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function soumettre(e: React.FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnCours(true);
    try {
      await seConnecter(telephone.trim(), motDePasse);
    } catch (err) {
      if (err instanceof ApiError) {
        setErreur(
          err.statut === 401 ? "Téléphone ou mot de passe incorrect." : err.message,
        );
      } else if (err instanceof ErreurReseau) {
        setErreur("Réseau indisponible. Vérifie ta connexion.");
      } else {
        setErreur("Connexion impossible.");
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <IonPage>
      <IonContent className="ion-padding">
        <div style={{ maxWidth: 420, margin: "0 auto", paddingTop: "12vh" }}>
          <IonText color="primary">
            <h1 style={{ fontWeight: 700, marginBottom: 4 }}>EcoCity</h1>
          </IonText>
          <IonText>
            <p style={{ marginTop: 0, opacity: 0.7 }}>App Personnel — connexion</p>
          </IonText>

          <form onSubmit={soumettre}>
            <IonList inset>
              <IonItem>
                <IonInput
                  label="Téléphone"
                  labelPlacement="stacked"
                  type="tel"
                  inputmode="tel"
                  autocomplete="username"
                  placeholder="+2376XXXXXXXX"
                  value={telephone}
                  onIonInput={(e) => setTelephone(e.detail.value ?? "")}
                  required
                />
              </IonItem>
              <IonItem>
                <IonInput
                  label="Mot de passe"
                  labelPlacement="stacked"
                  type="password"
                  autocomplete="current-password"
                  value={motDePasse}
                  onIonInput={(e) => setMotDePasse(e.detail.value ?? "")}
                  required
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
                type="submit"
                expand="block"
                disabled={enCours || !telephone || !motDePasse}
              >
                {enCours ? "Connexion…" : "Se connecter"}
              </IonButton>
            </div>
          </form>
        </div>
      </IonContent>
    </IonPage>
  );
}
