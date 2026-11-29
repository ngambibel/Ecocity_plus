import {
  ApiError,
  ErreurReseau,
  type CommandeGazResume,
  type PrixFormatGaz,
} from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonInput,
  IonItem,
  IonLabel,
  IonList,
  IonModal,
  IonNote,
  IonRadio,
  IonRadioGroup,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle, cubeOutline } from "ionicons/icons";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

export interface CibleGaz {
  domicile_id: string;
  repere: string;
}

type Phase = "choix" | "livraison";

export function CommanderGazModal({
  cible,
  onFermer,
}: {
  cible: CibleGaz | null;
  onFermer: (commande: boolean) => void;
}) {
  const { client } = useAuth();
  const [phase, setPhase] = useState<Phase>("choix");
  const [stock, setStock] = useState<PrixFormatGaz[]>([]);
  const [chargement, setChargement] = useState(false);
  const [format, setFormat] = useState<string>("");
  const [quantite, setQuantite] = useState<number>(1);
  const [erreur, setErreur] = useState<string | null>(null);
  const [resume, setResume] = useState<CommandeGazResume | null>(null);

  const prixChoisi = stock.find((s) => s.format === format)?.prix_unitaire ?? 0;

  const reinit = useCallback(() => {
    setPhase("choix");
    setFormat("");
    setQuantite(1);
    setErreur(null);
    setResume(null);
  }, []);

  // Charge le stock disponible à l'ouverture.
  useEffect(() => {
    if (!cible) return;
    setChargement(true);
    setErreur(null);
    client
      .stockGaz(cible.domicile_id)
      .then((s) => {
        setStock(s);
        if (s.length) setFormat(s[0]!.format);
      })
      .catch((err) => setErreur(err instanceof ApiError ? err.message : "Chargement impossible."))
      .finally(() => setChargement(false));
  }, [cible, client]);

  if (!cible) return <IonModal isOpen={false} />;

  async function commander() {
    setErreur(null);
    try {
      // Toute commande se règle à la livraison (espèces) : pas de prépaiement Mobile Money.
      const r = await client.commanderGaz({
        domicile_id: cible!.domicile_id,
        format: format as PrixFormatGaz["format"],
        quantite,
      });
      setResume(r);
      setPhase("livraison");
    } catch (err) {
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Commande impossible.");
    }
  }

  function fermer(commande: boolean) {
    reinit();
    onFermer(commande);
  }

  const abouti = phase === "livraison";

  return (
    <IonModal isOpen={cible !== null} onDidDismiss={() => fermer(abouti)}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Commander du gaz</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={() => fermer(abouti)}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonNote style={{ display: "block", marginBottom: 12 }}>{cible.repere || "Mon domicile"}</IonNote>

        {phase === "choix" && (
          <>
            {chargement ? (
              <div style={{ textAlign: "center", marginTop: 24 }}><IonSpinner name="crescent" /></div>
            ) : stock.length === 0 ? (
              <IonNote color="warning">Aucun format disponible pour le moment dans ta ville.</IonNote>
            ) : (
              <>
                <IonText><p style={{ margin: "0 0 4px", fontWeight: 600 }}>Format</p></IonText>
                <IonRadioGroup value={format} onIonChange={(e) => setFormat(e.detail.value)}>
                  <IonList inset>
                    {stock.map((s) => (
                      <IonItem key={s.format}>
                        <IonRadio value={s.format}>
                          <IonLabel>{s.format_libelle} — {s.prix_unitaire} FCFA</IonLabel>
                        </IonRadio>
                      </IonItem>
                    ))}
                  </IonList>
                </IonRadioGroup>

                <IonItem>
                  <IonLabel>Quantité</IonLabel>
                  <IonInput
                    type="number" min={1} max={10} value={quantite}
                    onIonInput={(e) => setQuantite(Math.max(1, Number(e.detail.value) || 1))}
                    style={{ textAlign: "right" }}
                  />
                </IonItem>

                <IonNote style={{ display: "block", margin: "10px 0" }}>
                  À régler <b>en espèces à la livraison</b>. Le livreur reprend ta bouteille vide
                  et te laisse une pleine (la 1re livraison te fournit la bouteille).
                </IonNote>

                {erreur && <IonNote color="danger" style={{ display: "block" }}>{erreur}</IonNote>}
                <IonButton expand="block" disabled={!format} onClick={() => void commander()}>
                  <IonIcon slot="start" icon={cubeOutline} />
                  Commander {prixChoisi ? `${prixChoisi * quantite} FCFA` : ""}
                </IonButton>
              </>
            )}
          </>
        )}

        {phase === "livraison" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>Commande enregistrée</h2></IonText>
            <IonNote style={{ display: "block" }}>
              À régler <b>{resume ? `${resume.montant} FCFA ` : ""}en espèces à la livraison</b>.
              {resume?.livraison_offerte ? " Frais de livraison offerts 🎁." : null}
              {resume?.avec_echange
                ? " Prépare ta bouteille vide pour l'échange."
                : " Le livreur te fournit la bouteille."}
            </IonNote>
            <div className="ion-padding">
              <IonButton expand="block" onClick={() => fermer(true)}>Terminer</IonButton>
            </div>
          </div>
        )}
      </IonContent>
    </IonModal>
  );
}
