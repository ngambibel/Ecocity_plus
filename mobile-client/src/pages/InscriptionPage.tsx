import { ApiError, ErreurReseau } from "@ecocity/api-client";
import {
  IonButton,
  IonContent,
  IonInput,
  IonNote,
  IonPage,
  IonSpinner,
  IonText,
} from "@ionic/react";
import { useState } from "react";

import emblem from "../assets/emblem.png";
import { CartePin } from "../components/CartePin";
import { ChampMotDePasse } from "../components/ChampMotDePasse";
import { ChampTelephone } from "../components/ChampTelephone";
import { positionActuelle, type Position } from "../native/geo";
import { useAuth } from "../state/AuthContext";

export function InscriptionPage({ onConnexion }: { onConnexion: () => void }) {
  const { client, seConnecter } = useAuth();
  const [nom, setNom] = useState("");
  const [telephone, setTelephone] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [repere, setRepere] = useState("");
  const [position, setPosition] = useState<Position | null>(null);
  const [localisation, setLocalisation] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function meLocaliser() {
    setErreur(null);
    setLocalisation(true);
    try {
      setPosition(await positionActuelle());
    } catch {
      setErreur("Localisation indisponible — place l'épingle à la main sur la carte.");
    } finally {
      setLocalisation(false);
    }
  }

  async function soumettre(e: React.FormEvent) {
    e.preventDefault();
    setErreur(null);
    if (!nom.trim()) {
      setErreur("Entre ton nom complet.");
      return;
    }
    if (!telephone) {
      setErreur("Entre ton numéro de téléphone.");
      return;
    }
    if (motDePasse.length < 6) {
      setErreur("Le mot de passe doit faire au moins 6 caractères.");
      return;
    }
    if (!position) {
      setErreur("Indique l'emplacement de ton domicile sur la carte.");
      return;
    }
    setEnCours(true);
    try {
      await client.inscrire({
        nom: nom.trim(),
        telephone: telephone.trim(),
        mot_de_passe: motDePasse,
        lat: position.lat,
        lng: position.lng,
        repere: repere.trim(),
      });
      // Connexion immédiate avec les identifiants choisis.
      await seConnecter(telephone.trim(), motDePasse);
    } catch (err) {
      if (err instanceof ApiError) setErreur(err.message);
      else if (err instanceof ErreurReseau) setErreur("Réseau indisponible. Réessaie.");
      else setErreur("Inscription impossible.");
    } finally {
      setEnCours(false);
    }
  }

  const complet = nom && telephone && motDePasse && position;

  return (
    <IonPage>
      <IonContent className="eco-bg ion-padding">
        <div className="eco-hero" style={{ paddingTop: "6vh", textAlign: "center" }}>
          <img src={emblem} alt="EcoCity" className="eco-logo-img sm" />
          <h1 className="eco-title">Créer mon compte</h1>
          <p className="eco-sub">Rejoins EcoCity et gère ta collecte à domicile.</p>

          <form onSubmit={soumettre} style={{ marginTop: 22 }}>
            <IonInput
              className="eco-field" fill="solid" label="Nom complet" labelPlacement="stacked"
              value={nom} onIonInput={(e) => setNom(e.detail.value ?? "")} required
            />
            <ChampTelephone label="Téléphone (Mobile Money)" onChange={setTelephone} />
            <ChampMotDePasse value={motDePasse} onChange={setMotDePasse} autocomplete="new-password" />
            <IonInput
              className="eco-field" fill="solid" label="Repère (optionnel)" labelPlacement="stacked"
              placeholder="Ex. face pharmacie, portail bleu"
              value={repere} onIonInput={(e) => setRepere(e.detail.value ?? "")}
            />

            <IonText>
              <p style={{ margin: "14px 2px 8px", fontWeight: 600 }}>Où se trouve ton domicile ?</p>
              <p style={{ margin: "0 2px 10px", opacity: 0.6, fontSize: 13 }}>
                Place l'épingle (un agent confirmera l'emplacement exact).
              </p>
            </IonText>
            <CartePin valeur={position} onChange={setPosition} />
            <IonButton
              expand="block" fill="outline" style={{ marginTop: 10 }}
              disabled={localisation} onClick={() => void meLocaliser()}
            >
              {localisation ? <IonSpinner name="dots" /> : "📍 Utiliser ma position"}
            </IonButton>

            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "10px 2px" }}>{erreur}</IonNote>
            )}

            <IonButton
              className="eco-cta" type="submit" expand="block" style={{ marginTop: 16 }}
              disabled={enCours || !complet}
            >
              {enCours ? "Création…" : "Créer mon compte"}
            </IonButton>
          </form>

          <div className="eco-switch">
            J'ai déjà un compte · <a onClick={onConnexion}>Se connecter</a>
          </div>
        </div>
      </IonContent>
    </IonPage>
  );
}
