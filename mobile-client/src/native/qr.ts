/**
 * Scan du QR du domicile.
 *
 * - **Natif** (Android/iOS via Capacitor) : scanner MLKit.
 * - **Web / PWA** : caméra du navigateur décodée par ZXing, dans un overlay plein écran.
 *
 * Dans les deux cas : `Promise<string | null>` — le jeton lu, ou `null` si l'utilisateur
 * annule. En cas d'impossibilité matérielle (pas de caméra, permission refusée),
 * on lève `ScanIndisponible` et l'UI bascule sur la saisie manuelle du jeton.
 */
import { Capacitor } from "@capacitor/core";

export class ScanIndisponible extends Error {
  constructor(message = "Scan QR indisponible sur cet appareil.") {
    super(message);
    this.name = "ScanIndisponible";
  }
}

export async function scannerQr(): Promise<string | null> {
  if (Capacitor.isNativePlatform()) return scannerNatif();
  return scannerWeb();
}

/** Scan natif (Capacitor MLKit). */
async function scannerNatif(): Promise<string | null> {
  let mod: typeof import("@capacitor-mlkit/barcode-scanning");
  try {
    mod = await import("@capacitor-mlkit/barcode-scanning");
  } catch {
    throw new ScanIndisponible();
  }
  const { BarcodeScanner, BarcodeFormat } = mod;
  const supporte = await BarcodeScanner.isSupported().catch(() => ({ supported: false }));
  if (!supporte.supported) throw new ScanIndisponible();
  const perm = await BarcodeScanner.requestPermissions();
  if (perm.camera !== "granted" && perm.camera !== "limited") throw new ScanIndisponible();
  const { barcodes } = await BarcodeScanner.scan({ formats: [BarcodeFormat.QrCode] });
  return barcodes[0]?.rawValue ?? null;
}

/** Scan web : caméra + ZXing dans un overlay créé à la volée (aucune dépendance React). */
async function scannerWeb(): Promise<string | null> {
  if (!navigator.mediaDevices?.getUserMedia || !window.isSecureContext) {
    throw new ScanIndisponible("La caméra nécessite HTTPS et un navigateur compatible.");
  }

  const { BrowserQRCodeReader } = await import("@zxing/browser").catch(() => {
    throw new ScanIndisponible();
  });

  const overlay = construireOverlay();
  document.body.appendChild(overlay.racine);
  document.body.style.overflow = "hidden";

  const reader = new BrowserQRCodeReader(undefined, { delayBetweenScanAttempts: 150 });

  return new Promise<string | null>((resolve, reject) => {
    let fini = false;
    let controls: { stop: () => void } | undefined;

    const fermer = (valeur: string | null, erreur?: Error) => {
      if (fini) return;
      fini = true;
      try {
        controls?.stop();
      } catch {
        /* déjà arrêté */
      }
      overlay.racine.remove();
      document.body.style.overflow = "";
      if (erreur) reject(erreur);
      else resolve(valeur);
    };

    overlay.fermer.onclick = () => fermer(null);

    reader
      .decodeFromConstraints(
        { video: { facingMode: { ideal: "environment" } } },
        overlay.video,
        (result, _err, ctrl) => {
          controls = ctrl;
          if (result) fermer(result.getText());
        },
      )
      .then((ctrl) => {
        controls = ctrl;
      })
      .catch((e) => {
        const nom = (e as { name?: string })?.name ?? "";
        if (nom === "NotAllowedError" || nom === "SecurityError") {
          fermer(null, new ScanIndisponible("Accès à la caméra refusé."));
        } else {
          fermer(null, new ScanIndisponible("Aucune caméra disponible."));
        }
      });
  });
}

/** Overlay plein écran : vidéo, cadre de visée, consigne et bouton Fermer. */
function construireOverlay() {
  const racine = document.createElement("div");
  racine.setAttribute("role", "dialog");
  racine.setAttribute("aria-label", "Scanner un QR code");
  Object.assign(racine.style, {
    position: "fixed",
    inset: "0",
    zIndex: "100000",
    background: "#000",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
  } as Partial<CSSStyleDeclaration>);

  const video = document.createElement("video");
  video.setAttribute("playsinline", "true");
  video.muted = true;
  Object.assign(video.style, {
    position: "absolute",
    inset: "0",
    width: "100%",
    height: "100%",
    objectFit: "cover",
  } as Partial<CSSStyleDeclaration>);

  const cadre = document.createElement("div");
  Object.assign(cadre.style, {
    position: "relative",
    width: "min(70vw, 260px)",
    aspectRatio: "1 / 1",
    border: "3px solid #37D67A",
    borderRadius: "16px",
    boxShadow: "0 0 0 100vmax rgba(0,0,0,0.45)",
  } as Partial<CSSStyleDeclaration>);

  const consigne = document.createElement("p");
  consigne.textContent = "Vise le QR collé sur ta poubelle";
  Object.assign(consigne.style, {
    position: "absolute",
    bottom: "15%",
    color: "#fff",
    font: "500 15px system-ui, sans-serif",
    textAlign: "center",
    padding: "0 24px",
    textShadow: "0 1px 4px rgba(0,0,0,0.8)",
  } as Partial<CSSStyleDeclaration>);

  const fermer = document.createElement("button");
  fermer.textContent = "Fermer";
  fermer.setAttribute("aria-label", "Fermer le scanner");
  Object.assign(fermer.style, {
    position: "absolute",
    top: "max(16px, env(safe-area-inset-top))",
    right: "16px",
    padding: "10px 16px",
    background: "rgba(255,255,255,0.15)",
    color: "#fff",
    border: "0",
    borderRadius: "999px",
    font: "600 15px system-ui, sans-serif",
    backdropFilter: "blur(6px)",
  } as Partial<CSSStyleDeclaration>);

  racine.append(video, cadre, consigne, fermer);
  return { racine, video, fermer };
}
