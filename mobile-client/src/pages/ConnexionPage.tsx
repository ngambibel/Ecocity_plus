import { ApiError, ErreurReseau } from "@ecocity/api-client";
import { IonButton, IonContent, IonNote, IonPage } from "@ionic/react";
import { useState } from "react";

import logoFull from "../assets/logo_full.png";
import { ChampMotDePasse } from "../components/ChampMotDePasse";
import { ChampTelephone } from "../components/ChampTelephone";
import { useAuth } from "../state/AuthContext";

export function ConnexionPage({ onInscription }: { onInscription: () => void }) {
  const { seConnecter } = useAuth();
  const [telephone, setTelephone] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function soumettre(e: React.FormEvent) {
    e.preventDefault();
    setErreur(null);
    if (!telephone) {
      setErreur("Entre ton numéro de téléphone.");
      return;
    }
    if (!motDePasse) {
      setErreur("Entre ton mot de passe.");
      return;
    }
    setEnCours(true);
    try {
      await seConnecter(telephone, motDePasse);
    } catch (err) {
      if (err instanceof ApiError) {
        setErreur(err.statut === 401 ? "Téléphone ou mot de passe incorrect." : err.message);
      } else if (err instanceof ErreurReseau) {
        setErreur("Pas de connexion. Vérifie ton réseau et réessaie.");
      } else {
        setErreur("Connexion impossible pour le moment.");
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <IonPage>
      <IonContent className="eco-bg ion-padding">
        <div className="eco-hero" style={{ textAlign: "center" }}>
          <img src={logoFull} alt="EcoCity" className="eco-logo-img" />
          <p className="eco-sub">Mon abonnement de collecte à domicile</p>

          <form onSubmit={soumettre} style={{ marginTop: 26, textAlign: "left" }}>
            <ChampTelephone onChange={setTelephone} />
            <ChampMotDePasse value={motDePasse} onChange={setMotDePasse} autocomplete="current-password" />

            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "8px 2px" }}>{erreur}</IonNote>
            )}

            <IonButton
              className="eco-cta" type="submit" expand="block" style={{ marginTop: 16 }}
              disabled={enCours}
            >
              {enCours ? "Connexion…" : "Se connecter"}
            </IonButton>
          </form>

          <div className="eco-switch">
            Pas encore client ? · <a onClick={onInscription}>Créer un compte</a>
          </div>
        </div>
      </IonContent>
    </IonPage>
  );
}
