import { ApiError, type DomicileResume, ErreurReseau } from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonModal,
  IonNote,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { downloadOutline } from "ionicons/icons";
import QRCode from "qrcode";
import { useEffect, useState } from "react";

import emblem from "../assets/emblem.png";
import { enregistrerPdf } from "../native/telechargerPdf";
import { useAuth } from "../state/AuthContext";

/** Rend le QR du `jeton` sur un canvas et incruste l'emblème EcoCity au centre. */
async function qrAvecLogo(jeton: string): Promise<string> {
  const canvas = document.createElement("canvas");
  await QRCode.toCanvas(canvas, jeton, { width: 280, margin: 2, errorCorrectionLevel: "H" });
  const ctx = canvas.getContext("2d");
  if (!ctx) return canvas.toDataURL("image/png");

  const logo = new Image();
  logo.src = emblem;
  await new Promise<void>((resolve) => {
    logo.onload = () => resolve();
    logo.onerror = () => resolve();
  });
  if (logo.width) {
    const taille = canvas.width * 0.24;
    const marge = taille * 0.18;
    const pad = taille + 2 * marge;
    const x = (canvas.width - pad) / 2;
    const y = (canvas.height - pad) / 2;
    ctx.fillStyle = "#fff";
    ctx.fillRect(x, y, pad, pad);
    const ratio = taille / Math.max(logo.width, logo.height);
    const lw = logo.width * ratio;
    const lh = logo.height * ratio;
    ctx.drawImage(logo, (canvas.width - lw) / 2, (canvas.height - lh) / 2, lw, lh);
  }
  return canvas.toDataURL("image/png");
}

/**
 * Affiche le QR d'un domicile. Le QR est **généré localement** depuis le jeton
 * (fonctionne hors connexion). Le PDF, lui, nécessite le réseau.
 */
export function QrModal({
  domicile,
  onFermer,
}: {
  domicile: DomicileResume | null;
  onFermer: () => void;
}) {
  const { client, claims } = useAuth();
  const [dataUrl, setDataUrl] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);
  const [telechargement, setTelechargement] = useState(false);

  const jeton = domicile?.qr_jeton ?? null;

  useEffect(() => {
    let annule = false;
    setDataUrl(null);
    if (!jeton) return;
    void qrAvecLogo(jeton)
      .then((url) => {
        if (!annule) setDataUrl(url);
      })
      .catch(() => {
        if (!annule) setErreur("Impossible d'afficher le QR.");
      });
    return () => {
      annule = true;
    };
  }, [jeton]);

  async function telecharger() {
    if (!domicile) return;
    setErreur(null);
    setTelechargement(true);
    try {
      const bytes = await client.telechargerBinaire(
        `/api/v1/moi/domiciles/${domicile.domicile_id}/qr.pdf`,
      );
      await enregistrerPdf(bytes, `qr-ecocity-${domicile.domicile_id}.pdf`);
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("PDF indisponible hors connexion.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Téléchargement impossible.");
    } finally {
      setTelechargement(false);
    }
  }

  return (
    <IonModal isOpen={domicile !== null} onDidDismiss={onFermer}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Mon QR de collecte</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={onFermer}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <div style={{ textAlign: "center", maxWidth: 360, margin: "0 auto" }}>
          {!jeton ? (
            <IonNote color="warning" style={{ display: "block", padding: 24 }}>
              Ton QR n'est pas encore activé. Un agent EcoCity viendra poser l'autocollant
              sur ta poubelle.
            </IonNote>
          ) : (
            <>
              <div
                style={{
                  background: "#fff", borderRadius: 18, padding: 16, display: "inline-block",
                  margin: "12px 0", boxShadow: "0 10px 30px rgba(0,0,0,.35)",
                }}
              >
                {dataUrl ? (
                  <img src={dataUrl} alt="Mon QR" width={260} height={260} style={{ display: "block" }} />
                ) : (
                  <div style={{ width: 260, height: 260, display: "grid", placeItems: "center" }}>
                    <IonSpinner name="crescent" />
                  </div>
                )}
              </div>

              <IonText>
                <h2 style={{ margin: "4px 0 0", fontWeight: 800 }}>{claims?.nom || "Mon domicile"}</h2>
                <p style={{ margin: "2px 0 0", opacity: 0.7 }}>
                  {domicile?.repere || "Domicile"} · Zone {domicile?.zone}
                </p>
              </IonText>

              <IonNote style={{ display: "block", margin: "14px 0", opacity: 0.7 }}>
                Présente ce QR au collecteur pour confirmer la collecte, ou scanne-le pour
                renouveler ton abonnement. Il reste accessible hors connexion.
              </IonNote>

              <IonButton
                className="eco-cta" expand="block" disabled={telechargement}
                onClick={() => void telecharger()}
              >
                <IonIcon slot="start" icon={downloadOutline} />
                {telechargement ? "Préparation…" : "Télécharger en PDF"}
              </IonButton>

              {erreur && (
                <IonNote color="danger" style={{ display: "block", marginTop: 10 }}>{erreur}</IonNote>
              )}
            </>
          )}
        </div>
      </IonContent>
    </IonModal>
  );
}
