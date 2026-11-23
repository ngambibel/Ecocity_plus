/** Encart affiché tant que le numéro du compte n'est pas vérifié (code WhatsApp ou dicté par EcoCity). */
import { ApiError } from "@ecocity/api-client";
import { IonButton, IonCard, IonCardContent, IonCardHeader, IonCardTitle, IonInput, IonNote } from "@ionic/react";
import { useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

export function VerifierTelephone({ onVerifie }: { onVerifie: () => void }) {
  const { client } = useAuth();
  const [verifie, setVerifie] = useState(true);
  const [code, setCode] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [occupe, setOccupe] = useState(false);

  useEffect(() => {
    let annule = false;
    client.telephoneVerifie().then((v) => !annule && setVerifie(v)).catch(() => undefined);
    return () => {
      annule = true;
    };
  }, [client]);

  async function executer(action: () => Promise<void>) {
    setOccupe(true);
    setMessage(null);
    try {
      await action();
    } catch (err) {
      setMessage(err instanceof ApiError ? err.message : "Connexion impossible.");
    } finally {
      setOccupe(false);
    }
  }

  if (verifie) return null;
  return (
    <IonCard>
      <IonCardHeader><IonCardTitle style={{ fontSize: "1.1rem" }}>Vérifie ton numéro</IonCardTitle></IonCardHeader>
      <IonCardContent>
        <p>Saisis le code reçu sur WhatsApp pour voir tes domiciles et payer.</p>
        <IonInput label="Code" labelPlacement="stacked" inputmode="numeric" maxlength={6} value={code}
          onIonInput={(e) => setCode(e.detail.value ?? "")} />
        {message && <IonNote style={{ display: "block", marginTop: 8 }}>{message}</IonNote>}
        <IonButton size="small" disabled={occupe || code.length !== 6}
          onClick={() => void executer(async () => {
            await client.verifierTelephone(code);
            setVerifie(true);
            onVerifie();
          })}>Valider</IonButton>
        <IonButton size="small" fill="outline" disabled={occupe}
          onClick={() => void executer(async () => {
            await client.envoyerCodeTelephone();
            setMessage("Code demandé. Regarde tes messages WhatsApp.");
          })}>Recevoir sur WhatsApp</IonButton>
      </IonCardContent>
    </IonCard>
  );
}
