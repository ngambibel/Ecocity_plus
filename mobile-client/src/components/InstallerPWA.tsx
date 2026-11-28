/**
 * Bannière d'installation de la PWA.
 *
 * - Android / Chrome / Edge / Windows : capte l'événement `beforeinstallprompt` et propose
 *   un bouton « Installer » qui déclenche l'invite native.
 * - iOS / Safari : pas d'invite programmable → on affiche la marche à suivre (Partager →
 *   « Sur l'écran d'accueil »).
 * - Masquée si déjà installée (mode autonome), sur app native, ou après fermeture.
 */
import { Capacitor } from "@capacitor/core";
import { IonButton, IonIcon } from "@ionic/react";
import { closeOutline, downloadOutline, shareOutline } from "ionicons/icons";
import { useEffect, useState } from "react";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

function estAutonome(): boolean {
  if (typeof window === "undefined") return false;
  return (
    window.matchMedia?.("(display-mode: standalone)").matches ||
    (navigator as unknown as { standalone?: boolean }).standalone === true
  );
}

function estIOS(): boolean {
  const ua = navigator.userAgent || "";
  const iOS = /iphone|ipad|ipod/i.test(ua);
  const iPadOS = navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1;
  return iOS || iPadOS;
}

export function InstallerPWA() {
  const [invite, setInvite] = useState<BeforeInstallPromptEvent | null>(null);
  const [masque, setMasque] = useState(false);

  useEffect(() => {
    const surInvite = (e: Event) => {
      e.preventDefault();
      setInvite(e as BeforeInstallPromptEvent);
    };
    const surInstalle = () => setInvite(null);
    window.addEventListener("beforeinstallprompt", surInvite);
    window.addEventListener("appinstalled", surInstalle);
    return () => {
      window.removeEventListener("beforeinstallprompt", surInvite);
      window.removeEventListener("appinstalled", surInstalle);
    };
  }, []);

  if (Capacitor.isNativePlatform() || estAutonome() || masque) return null;

  const base: React.CSSProperties = {
    display: "flex",
    alignItems: "center",
    gap: 10,
    margin: "12px 16px 0",
    padding: "10px 12px",
    borderRadius: 14,
    background: "rgba(55,214,122,0.12)",
    border: "1px solid rgba(55,214,122,0.35)",
  };

  if (invite) {
    return (
      <div style={base}>
        <IonIcon icon={downloadOutline} style={{ fontSize: 22, color: "#37D67A" }} />
        <span style={{ flex: 1, fontSize: 13.5 }}>Installe EcoCity sur ton appareil.</span>
        <IonButton
          size="small"
          onClick={async () => {
            await invite.prompt();
            await invite.userChoice.catch(() => undefined);
            setInvite(null);
          }}
        >
          Installer
        </IonButton>
      </div>
    );
  }

  if (estIOS()) {
    return (
      <div style={base}>
        <IonIcon icon={shareOutline} style={{ fontSize: 20, color: "#37D67A" }} />
        <span style={{ flex: 1, fontSize: 13 }}>
          Installe EcoCity : appuie sur <b>Partager</b>, puis <b>« Sur l'écran d'accueil »</b>.
        </span>
        <IonButton fill="clear" size="small" aria-label="Fermer" onClick={() => setMasque(true)}>
          <IonIcon slot="icon-only" icon={closeOutline} />
        </IonButton>
      </div>
    );
  }

  return null;
}
