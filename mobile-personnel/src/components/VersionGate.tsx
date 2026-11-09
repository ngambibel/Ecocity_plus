/**
 * Version-gating (§9) : au démarrage, on demande au serveur si l'app doit (blocage dur)
 * ou peut (bandeau souple) se mettre à jour.
 *
 * - `obligatoire` → écran bloquant tant que l'app n'est pas mise à jour.
 * - `recommandee` → bandeau fermable en haut de l'app.
 * - erreur réseau / serveur → on **n'empêche pas** l'usage (fail-open) : le gating ne doit
 *   jamais rendre l'app inutilisable parce que le serveur est momentanément injoignable.
 */
import { type VersionGate as VersionVerdict } from "@ecocity/api-client";
import { App as CapApp } from "@capacitor/app";
import { Capacitor } from "@capacitor/core";
import {
  IonButton,
  IonContent,
  IonIcon,
  IonNote,
  IonPage,
  IonText,
} from "@ionic/react";
import { arrowUpCircleOutline, cloudDownloadOutline } from "ionicons/icons";
import { useEffect, useState, type ReactNode } from "react";

import { APP_ID, APP_VERSION } from "../config";
import { useAuth } from "../state/AuthContext";

type Plateforme = "android" | "ios" | "web";

function plateformeCourante(): Plateforme {
  const p = Capacitor.getPlatform();
  return p === "android" || p === "ios" ? p : "web";
}

async function versionInstallee(): Promise<string> {
  try {
    const info = await CapApp.getInfo();
    return info.version || APP_VERSION;
  } catch {
    return APP_VERSION; // web / dev : pas d'info native
  }
}

function ouvrirStore(url: string) {
  if (url) window.open(url, "_system");
}

export function VersionGate({ children }: { children: ReactNode }) {
  const { client } = useAuth();
  const [verdict, setVerdict] = useState<VersionVerdict | null>(null);
  const [banniereFermee, setBanniereFermee] = useState(false);

  useEffect(() => {
    let annule = false;
    void (async () => {
      try {
        const g = await client.verifierVersion({
          app: APP_ID,
          plateforme: plateformeCourante(),
          version: await versionInstallee(),
        });
        if (!annule) setVerdict(g);
      } catch {
        /* fail-open : serveur injoignable → on laisse l'app fonctionner */
      }
    })();
    return () => {
      annule = true;
    };
  }, [client]);

  if (verdict?.obligatoire) {
    return (
      <IonPage>
        <IonContent className="ion-padding" style={{ textAlign: "center" }}>
          <div style={{ marginTop: "25vh" }}>
            <IonIcon icon={arrowUpCircleOutline} color="primary" style={{ fontSize: 72 }} />
            <IonText><h2>Mise à jour requise</h2></IonText>
            <IonNote style={{ display: "block", marginBottom: 20 }}>{verdict.message}</IonNote>
            {verdict.url_maj && (
              <IonButton expand="block" onClick={() => ouvrirStore(verdict.url_maj)}>
                <IonIcon slot="start" icon={cloudDownloadOutline} />
                Mettre à jour
              </IonButton>
            )}
          </div>
        </IonContent>
      </IonPage>
    );
  }

  return (
    <>
      {verdict?.recommandee && !banniereFermee && (
        <div style={{
          display: "flex", alignItems: "center", gap: 8,
          padding: "8px 12px", background: "var(--ion-color-warning, #ffd534)", color: "#1a1a1a",
        }}>
          <IonIcon icon={arrowUpCircleOutline} />
          <span style={{ flex: 1, fontSize: 14 }}>{verdict.message}</span>
          {verdict.url_maj && (
            <IonButton size="small" fill="clear" onClick={() => ouvrirStore(verdict.url_maj)}>Mettre à jour</IonButton>
          )}
          <IonButton size="small" fill="clear" onClick={() => setBanniereFermee(true)}>Plus tard</IonButton>
        </div>
      )}
      {children}
    </>
  );
}
