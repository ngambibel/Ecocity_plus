import { ApiError, ErreurReseau, type EnrolementResultat } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonButtons,
  IonCheckbox,
  IonContent,
  IonHeader,
  IonIcon,
  IonInput,
  IonItem,
  IonLabel,
  IonList,
  IonNote,
  IonPage,
  IonSelect,
  IonSelectOption,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import {
  buildOutline,
  checkmarkCircle,
  downloadOutline,
  locateOutline,
  logOutOutline,
  peopleOutline,
} from "ionicons/icons";
import { useState } from "react";

import { positionActuelle, type PositionAppareil } from "../native/geo";
import { enregistrerPdf } from "../native/telechargerPdf";
import { useAuth } from "../state/AuthContext";

export function EnrolementPage() {
  const { client, claims, seDeconnecter } = useAuth();
  const [nom, setNom] = useState("");
  const [telephone, setTelephone] = useState("");
  const [email, setEmail] = useState("");
  const [repere, setRepere] = useState("");
  const [volume, setVolume] = useState<"petit" | "moyen" | "gros">("moyen");
  const [nbPersonnes, setNbPersonnes] = useState("4");
  const [montant, setMontant] = useState("");
  const [payeAlavance, setPayeAlavance] = useState(false);
  const [pos, setPos] = useState<PositionAppareil | null>(null);
  const [gpsEnCours, setGpsEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [resultat, setResultat] = useState<EnrolementResultat | null>(null);
  const [qrEnCours, setQrEnCours] = useState(false);

  async function localiser() {
    setErreur(null);
    setGpsEnCours(true);
    try {
      setPos(await positionActuelle());
    } catch {
      setErreur("Position GPS indisponible — active la localisation.");
    } finally {
      setGpsEnCours(false);
    }
  }

  const precisionOk = pos?.precision != null && pos.precision <= 15;

  async function enroler() {
    setErreur(null);
    if (!pos) {
      setErreur("Capture d'abord la position GPS du domicile.");
      return;
    }
    setEnCours(true);
    try {
      const r = await client.enrolerDomicile({
        nom: nom.trim(),
        telephone: telephone.trim(),
        lat: pos.lat,
        lng: pos.lng,
        precision: pos.precision ?? 999,
        email: email.trim() || undefined,
        repere: repere.trim() || undefined,
        nb_personnes: Number(nbPersonnes) || 1,
        volume,
        montant_mensuel: montant ? Number(montant) : undefined,
        paye_a_lavance: payeAlavance || undefined,
      });
      setResultat(r);
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Enrôlement impossible.");
    } finally {
      setEnCours(false);
    }
  }

  async function telechargerQr() {
    if (!resultat) return;
    setErreur(null);
    setQrEnCours(true);
    try {
      const bytes = await client.telechargerQrPdfDomicile(resultat.domicile_id);
      await enregistrerPdf(bytes, `qr-ecocity-${resultat.domicile_id}.pdf`);
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible — réessaie une fois connecté.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Téléchargement du QR impossible.");
    } finally {
      setQrEnCours(false);
    }
  }

  function reinit() {
    setResultat(null);
    setNom("");
    setTelephone("");
    setEmail("");
    setRepere("");
    setMontant("");
    setPos(null);
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Enrôler un domicile</IonTitle>
          <IonButtons slot="end">
            <IonButton routerLink="/flotte" aria-label="Ajouter un tricycle">
              <IonIcon slot="icon-only" icon={buildOutline} />
            </IonButton>
            <IonButton routerLink="/collecteurs" aria-label="Ajouter un collecteur">
              <IonIcon slot="icon-only" icon={peopleOutline} />
            </IonButton>
            <IonButton onClick={() => void seDeconnecter()} aria-label="Se déconnecter">
              <IonIcon slot="icon-only" icon={logOutOutline} />
            </IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>

      <IonContent className="ion-padding">
        {resultat ? (
          <div style={{ textAlign: "center", marginTop: 32 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>{resultat.client} enrôlé</h2></IonText>
            <IonText>
              <p style={{ opacity: 0.8 }}>
                {resultat.hors_zone ? "Hors zone (à traiter plus tard)" : `Zone ${resultat.zone}`}
              </p>
            </IonText>
            <IonNote style={{ display: "block", marginTop: 8 }}>
              Colle le QR dont le jeton commence par <strong>{resultat.qr_jeton.slice(0, 8)}…</strong>
            </IonNote>
            {resultat.livraison_gaz_offerte && (
              <IonNote color="success" style={{ display: "block", marginTop: 8 }}>
                Abonnement encaissé 🎁 Livraison de gaz offerte accordée (1re commande).
              </IonNote>
            )}
            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "8px 16px" }}>{erreur}</IonNote>
            )}
            <div className="ion-padding">
              <IonButton expand="block" onClick={() => void telechargerQr()} disabled={qrEnCours}>
                {qrEnCours ? <IonSpinner name="dots" /> : (
                  <><IonIcon slot="start" icon={downloadOutline} />Télécharger le QR (PDF)</>
                )}
              </IonButton>
              <IonButton expand="block" fill="outline" onClick={reinit}>Enrôler un autre domicile</IonButton>
            </div>
          </div>
        ) : (
          <>
            <IonText>
              <p style={{ margin: "0 0 10px", opacity: 0.7 }}>Agent {claims?.nom || ""} · nouveau client</p>
            </IonText>

            <IonList inset>
              <IonItem>
                <IonInput label="Nom du client" labelPlacement="stacked" value={nom}
                  onIonInput={(e) => setNom(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonInput label="Téléphone (Mobile Money)" labelPlacement="stacked" type="tel"
                  inputmode="tel" placeholder="+2376XXXXXXXX" value={telephone}
                  onIonInput={(e) => setTelephone(e.detail.value ?? "")} required />
              </IonItem>
              <IonItem>
                <IonInput label="E-mail (facultatif)" labelPlacement="stacked" type="email"
                  value={email} onIonInput={(e) => setEmail(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonInput label="Repère / adresse" labelPlacement="stacked" value={repere}
                  onIonInput={(e) => setRepere(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonSelect label="Volume" labelPlacement="stacked" value={volume}
                  onIonChange={(e) => setVolume(e.detail.value)}>
                  <IonSelectOption value="petit">Petit</IonSelectOption>
                  <IonSelectOption value="moyen">Moyen</IonSelectOption>
                  <IonSelectOption value="gros">Gros</IonSelectOption>
                </IonSelect>
              </IonItem>
              <IonItem>
                <IonInput label="Personnes au foyer" labelPlacement="stacked" type="number"
                  value={nbPersonnes} onIonInput={(e) => setNbPersonnes(e.detail.value ?? "1")} />
              </IonItem>
              <IonItem>
                <IonInput label="Tarif mensuel proposé (FCFA, facultatif)" labelPlacement="stacked"
                  type="number" inputmode="numeric" value={montant}
                  onIonInput={(e) => setMontant(e.detail.value ?? "")} />
              </IonItem>
              <IonItem>
                <IonCheckbox checked={payeAlavance} disabled={!montant}
                  onIonChange={(e) => setPayeAlavance(e.detail.checked)}>
                  Abonnement payé à l'avance (encaisser maintenant)
                </IonCheckbox>
              </IonItem>
              {payeAlavance && (
                <IonItem lines="none">
                  <IonNote>
                    J'encaisse l'abonnement (espèces) : l'abonnement est ouvert et le client reçoit
                    une <b>livraison de gaz offerte</b> (frais de livraison) sur sa 1re commande.
                  </IonNote>
                </IonItem>
              )}
            </IonList>

            <IonItem lines="none" style={{ marginTop: 4 }}>
              <IonLabel>
                <h3>Position GPS du domicile</h3>
                {pos ? (
                  <p>
                    {pos.lat.toFixed(5)}, {pos.lng.toFixed(5)}{" "}
                    <IonBadge color={precisionOk ? "success" : "warning"}>
                      ±{Math.round(pos.precision ?? 0)} m
                    </IonBadge>
                  </p>
                ) : (
                  <p style={{ opacity: 0.7 }}>Non capturée — précision &lt; 15 m exigée.</p>
                )}
              </IonLabel>
              <IonButton slot="end" fill="outline" onClick={() => void localiser()} disabled={gpsEnCours}>
                {gpsEnCours ? <IonSpinner name="dots" /> : <><IonIcon slot="start" icon={locateOutline} />Localiser</>}
              </IonButton>
            </IonItem>

            {pos && !precisionOk && (
              <IonNote color="warning" style={{ display: "block", padding: "4px 16px" }}>
                Précision insuffisante : rapproche-toi et relocalise (le serveur refuse au-delà de 15 m).
              </IonNote>
            )}
            {erreur && (
              <IonNote color="danger" style={{ display: "block", padding: "4px 16px" }}>{erreur}</IonNote>
            )}

            <div className="ion-padding">
              <IonButton expand="block" disabled={enCours || !nom || !telephone || !pos}
                onClick={() => void enroler()}>
                {enCours ? "Enrôlement…" : "Enrôler le domicile"}
              </IonButton>
            </div>
          </>
        )}
      </IonContent>
    </IonPage>
  );
}
