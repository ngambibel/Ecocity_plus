/**
 * Prise de photo (Capacitor Camera ; impl. web via sélecteur de fichier/caméra).
 *
 * La photo est renvoyée en **data URL** (base64), transmise telle quelle au serveur
 * (champ texte `photo`). Qualité réduite pour limiter la taille en file hors ligne.
 */
import { Camera, CameraResultType, CameraSource } from "@capacitor/camera";

/** Ouvre la caméra et renvoie la photo en data URL, ou `null` si annulé. */
export async function prendrePhoto(): Promise<string | null> {
  try {
    const photo = await Camera.getPhoto({
      resultType: CameraResultType.DataUrl,
      source: CameraSource.Camera,
      quality: 55,
      correctOrientation: true,
      allowEditing: false,
    });
    return photo.dataUrl ?? null;
  } catch {
    // L'utilisateur a annulé la prise de vue.
    return null;
  }
}
