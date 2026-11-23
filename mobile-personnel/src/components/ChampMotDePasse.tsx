import { IonButton, IonIcon, IonInput } from "@ionic/react";
import { eyeOffOutline, eyeOutline } from "ionicons/icons";
import { useState } from "react";

/**
 * Champ mot de passe avec bascule afficher/masquer (œil).
 * `autocomplete` : "current-password" (connexion) ou "new-password" (inscription).
 */
export function ChampMotDePasse({
  value,
  onChange,
  label = "Mot de passe",
  autocomplete = "current-password",
  disabled,
}: {
  value: string;
  onChange: (v: string) => void;
  label?: string;
  autocomplete?: "current-password" | "new-password";
  disabled?: boolean;
}) {
  const [visible, setVisible] = useState(false);
  return (
    <IonInput
      className="eco-field"
      fill="solid"
      label={label}
      labelPlacement="stacked"
      type={visible ? "text" : "password"}
      autocomplete={autocomplete}
      value={value}
      disabled={disabled}
      onIonInput={(e) => onChange(e.detail.value ?? "")}
    >
      <IonButton
        slot="end"
        fill="clear"
        aria-label={visible ? "Masquer le mot de passe" : "Afficher le mot de passe"}
        onClick={() => setVisible((v) => !v)}
      >
        <IonIcon slot="icon-only" icon={visible ? eyeOffOutline : eyeOutline} />
      </IonButton>
    </IonInput>
  );
}
