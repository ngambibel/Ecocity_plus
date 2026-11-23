import { IonInput, IonSelect, IonSelectOption } from "@ionic/react";
import { useMemo, useState } from "react";

import { composerE164, PAYS, PAYS_DEFAUT } from "../data/telephone";

/**
 * Champ téléphone intelligent : sélecteur de pays (drapeau + indicatif) + numéro local.
 * L'utilisateur ne saisit PAS l'indicatif ; le composant émet l'E.164 complet via `onChange`.
 */
export function ChampTelephone({
  onChange,
  disabled,
  label = "Téléphone",
}: {
  onChange: (e164: string) => void;
  disabled?: boolean;
  label?: string;
}) {
  const [iso, setIso] = useState(PAYS_DEFAUT.iso);
  const [local, setLocal] = useState("");

  const pays = useMemo(() => PAYS.find((p) => p.iso === iso) ?? PAYS_DEFAUT, [iso]);

  function majPays(nouvelIso: string) {
    setIso(nouvelIso);
    const p = PAYS.find((x) => x.iso === nouvelIso) ?? PAYS_DEFAUT;
    onChange(composerE164(p.indicatif, local));
  }

  function majLocal(saisie: string) {
    setLocal(saisie);
    onChange(composerE164(pays.indicatif, saisie));
  }

  return (
    <div>
      <label className="eco-tel-label">{label}</label>
      <div className="eco-tel">
        <IonSelect
          className="eco-tel-pays"
          aria-label="Indicatif pays"
          value={iso}
          interface="action-sheet"
          disabled={disabled}
          selectedText={`${pays.drapeau} +${pays.indicatif}`}
          onIonChange={(e) => majPays(e.detail.value)}
        >
          {PAYS.map((p) => (
            <IonSelectOption key={p.iso} value={p.iso}>
              {p.drapeau} {p.nom} (+{p.indicatif})
            </IonSelectOption>
          ))}
        </IonSelect>
        <IonInput
          className="eco-tel-num"
          type="tel"
          inputmode="tel"
          autocomplete="tel-national"
          placeholder="6 12 34 56 78"
          value={local}
          disabled={disabled}
          onIonInput={(e) => majLocal(e.detail.value ?? "")}
        />
      </div>
    </div>
  );
}
