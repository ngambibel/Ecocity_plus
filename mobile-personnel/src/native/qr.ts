/**
 * Scan du QR du domicile (Capacitor MLKit Barcode Scanning, natif uniquement).
 *
 * Le plugin est chargé dynamiquement : sur le web (dev) ou si le module est absent,
 * `scannerQr` lève `ScanIndisponible` et l'UI bascule sur la **saisie manuelle du jeton**.
 * Le QR encode uniquement le jeton du domicile (aucune donnée nominative, cf. §3).
 */

export class ScanIndisponible extends Error {
  constructor() {
    super("Scan QR indisponible sur cet appareil.");
    this.name = "ScanIndisponible";
  }
}

/** Ouvre le scanner et renvoie le jeton lu, ou `null` si aucun code détecté. */
export async function scannerQr(): Promise<string | null> {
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
  if (perm.camera !== "granted" && perm.camera !== "limited") {
    throw new ScanIndisponible();
  }

  const { barcodes } = await BarcodeScanner.scan({ formats: [BarcodeFormat.QrCode] });
  return barcodes[0]?.rawValue ?? null;
}
