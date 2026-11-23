/**
 * Enregistre/partage un PDF téléchargé depuis l'API (authentifié).
 *
 * Natif : écrit dans le cache puis ouvre la feuille de partage (enregistrer, ouvrir…).
 * Web : déclenche un téléchargement de blob classique.
 */
import { Capacitor } from "@capacitor/core";
import { Directory, Filesystem } from "@capacitor/filesystem";
import { Share } from "@capacitor/share";

function base64DepuisBuffer(buffer: ArrayBuffer): string {
  let binaire = "";
  const octets = new Uint8Array(buffer);
  const pas = 0x8000;
  for (let i = 0; i < octets.length; i += pas) {
    binaire += String.fromCharCode(...octets.subarray(i, i + pas));
  }
  return btoa(binaire);
}

/** Sauvegarde le PDF (bytes) sous `nomFichier` et propose de l'ouvrir/partager. */
export async function enregistrerPdf(bytes: ArrayBuffer, nomFichier: string): Promise<void> {
  if (!Capacitor.isNativePlatform()) {
    const blob = new Blob([bytes], { type: "application/pdf" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = nomFichier;
    a.click();
    URL.revokeObjectURL(url);
    return;
  }

  const base64 = base64DepuisBuffer(bytes);
  const resultat = await Filesystem.writeFile({
    path: nomFichier,
    data: base64,
    directory: Directory.Cache,
  });
  await Share.share({
    title: "Mon QR EcoCity",
    text: "QR de collecte EcoCity",
    url: resultat.uri,
  });
}
