import {
  ApiError,
  ErreurReseau,
  type Operateur,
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
  IonNote,
  IonModal,
  IonRadio,
  IonRadioGroup,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle, closeCircle, cubeOutline } from "ionicons/icons";
import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "../state/AuthContext";

export interface CibleGaz {
  domicile_id: string;
  repere: string;
}

type Phase = "choix" | "attente" | "confirme" | "livraison" | "echoue";

const OPERATEURS: { valeur: Operateur; libelle: string }[] = [
  { valeur: "mtn", libelle: "MTN Mobile Money" },
  { valeur: "orange", libelle: "Orange Money" },
];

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
  const [operateur, setOperateur] = useState<Operateur>("mtn");
  const [erreur, setErreur] = useState<string | null>(null);
  const [reference, setReference] = useState<string>("");
  const timer = useRef<ReturnType<typeof setInterval>>();

  const prixChoisi = stock.find((s) => s.format === format)?.prix_unitaire ?? 0;

  const reinit = useCallback(() => {
    setPhase("choix");
    setFormat("");
    setQuantite(1);
    setOperateur("mtn");
    setErreur(null);
    setReference("");
    if (timer.current) clearInterval(timer.current);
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

  // Sondage du statut en phase « attente » (prépaiement Mobile Money).
  useEffect(() => {
    if (phase !== "attente" || !reference) return;
    timer.current = setInterval(async () => {
      try {
        const p = await client.statutPaiement(reference);
        if (p.statut === "confirme") setPhase("confirme");
        else if (p.statut === "echoue") setPhase("echoue");
      } catch {
        /* réseau : prochain tick */
      }
    }, 4000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [phase, reference, client]);

  if (!cible) return <IonModal isOpen={false} />;

  async function commander() {
    setErreur(null);
    try {
      const r = await client.commanderGaz({
        domicile_id: cible!.domicile_id,
        format: format as PrixFormatGaz["format"],
        quantite,
        operateur,
      });
      if (r.paiement) {
        setReference(r.paiement.reference);
        setPhase("attente");
      } else {
        setPhase("livraison");
      }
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

  const abouti = phase === "confirme" || phase === "livraison";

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
                  La 1re commande de la période se règle par Mobile Money ; les suivantes
                  <b> en espèces à la livraison</b>.
                </IonNote>

                <IonText><p style={{ margin: "8px 0 4px", fontWeight: 600 }}>Opérateur (si Mobile Money)</p></IonText>
                <IonRadioGroup value={operateur} onIonChange={(e) => setOperateur(e.detail.value)}>
                  <IonList inset>
                    {OPERATEURS.map((o) => (
                      <IonItem key={o.valeur}>
                        <IonRadio value={o.valeur}><IonLabel>{o.libelle}</IonLabel></IonRadio>
                      </IonItem>
                    ))}
                  </IonList>
                </IonRadioGroup>

                {erreur && <IonNote color="danger" style={{ display: "block" }}>{erreur}</IonNote>}
                <IonButton expand="block" disabled={!format} onClick={() => void commander()}>
                  <IonIcon slot="start" icon={cubeOutline} />
                  Commander {prixChoisi ? `${prixChoisi * quantite} FCFA` : ""}
                </IonButton>
              </>
            )}
          </>
        )}

        {phase === "attente" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonSpinner name="crescent" />
            <IonText><p>Validez le paiement sur votre téléphone…</p></IonText>
            <IonNote>Confirmez la demande Mobile Money reçue par SMS/USSD.</IonNote>
          </div>
        )}

        {phase === "confirme" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>Commande payée</h2></IonText>
            <IonNote>Un livreur te l'apportera bientôt.</IonNote>
            <div className="ion-padding">
              <IonButton expand="block" onClick={() => fermer(true)}>Terminer</IonButton>
            </div>
          </div>
        )}

        {phase === "livraison" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
            <IonText><h2>Commande enregistrée</h2></IonText>
            <IonNote>À régler <b>en espèces à la livraison</b>. Un livreur te l'apportera bientôt.</IonNote>
            <div className="ion-padding">
              <IonButton expand="block" onClick={() => fermer(true)}>Terminer</IonButton>
            </div>
          </div>
        )}

        {phase === "echoue" && (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonIcon icon={closeCircle} color="danger" style={{ fontSize: 64 }} />
            <IonText><h2>Paiement échoué</h2></IonText>
            <div className="ion-padding">
              <IonButton expand="block" fill="outline" onClick={() => setPhase("choix")}>Réessayer</IonButton>
            </div>
          </div>
        )}
      </IonContent>
    </IonModal>
  );
}
