import {
  ApiError,
  ErreurReseau,
  type MontantsRenouvellement,
  type Operateur,
} from "@ecocity/api-client";
import {
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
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
import { checkmarkCircle, closeCircle } from "ionicons/icons";
import { useCallback, useEffect, useRef, useState } from "react";

import { useAuth } from "../state/AuthContext";

export interface CibleRenouvellement {
  domicile_id: string;
  repere: string;
  montants: MontantsRenouvellement;
  origine?: "bouton" | "scan_qr";
}

type Phase = "choix" | "attente" | "confirme" | "echoue";

const OPERATEURS: { valeur: Operateur; libelle: string }[] = [
  { valeur: "mtn", libelle: "MTN Mobile Money" },
  { valeur: "orange", libelle: "Orange Money" },
];

export function RenouvelerModal({
  cible,
  onFermer,
}: {
  cible: CibleRenouvellement | null;
  onFermer: (renouvele: boolean) => void;
}) {
  const { client } = useAuth();
  const [phase, setPhase] = useState<Phase>("choix");
  const [duree, setDuree] = useState<string>("");
  const [operateur, setOperateur] = useState<Operateur>("mtn");
  const [erreur, setErreur] = useState<string | null>(null);
  const [reference, setReference] = useState<string>("");
  const [finAbo, setFinAbo] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval>>();

  const durees = cible ? Object.keys(cible.montants) : [];

  const reinit = useCallback(() => {
    setPhase("choix");
    setDuree("");
    setOperateur("mtn");
    setErreur(null);
    setReference("");
    setFinAbo(null);
    if (timer.current) clearInterval(timer.current);
  }, []);

  // Sélectionne la première durée par défaut à l'ouverture.
  useEffect(() => {
    if (cible && durees.length && !duree) setDuree(durees[0]!);
  }, [cible, durees, duree]);

  // Sondage du statut en phase « attente ».
  useEffect(() => {
    if (phase !== "attente" || !reference) return;
    timer.current = setInterval(async () => {
      try {
        const p = await client.statutPaiement(reference);
        if (p.statut === "confirme") {
          setFinAbo(p.abonnement_fin ?? null);
          setPhase("confirme");
        } else if (p.statut === "echoue") {
          setPhase("echoue");
        }
      } catch {
        /* réseau : on retentera au prochain tick */
      }
    }, 4000);
    return () => {
      if (timer.current) clearInterval(timer.current);
    };
  }, [phase, reference, client]);

  if (!cible) return <IonModal isOpen={false} />;

  async function payer() {
    setErreur(null);
    setPhase("attente");
    try {
      const r = await client.renouveler({
        domicile_id: cible!.domicile_id,
        duree_mois: Number(duree),
        operateur,
        origine: cible!.origine ?? "bouton",
      });
      setReference(r.reference);
    } catch (err) {
      setPhase("choix");
      if (err instanceof ErreurReseau) setErreur("Réseau indisponible.");
      else if (err instanceof ApiError) setErreur(err.message);
      else setErreur("Paiement impossible.");
    }
  }

  function fermer(renouvele: boolean) {
    reinit();
    onFermer(renouvele);
  }

  return (
    <IonModal isOpen={cible !== null} onDidDismiss={() => fermer(phase === "confirme")}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Renouveler</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={() => fermer(phase === "confirme")}>Fermer</IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <IonNote style={{ display: "block", marginBottom: 12 }}>{cible.repere || "Mon domicile"}</IonNote>

        {phase === "choix" && (
          <>
            {durees.length === 0 ? (
              <IonNote color="danger">Aucun tarif validé pour ce domicile.</IonNote>
            ) : (
              <>
                <IonText><p style={{ margin: "0 0 4px", fontWeight: 600 }}>Durée</p></IonText>
                <IonRadioGroup value={duree} onIonChange={(e) => setDuree(e.detail.value)}>
                  <IonList inset>
                    {durees.map((d) => (
                      <IonItem key={d}>
                        <IonRadio value={d}>
                          <IonLabel>{d} mois — {cible.montants[d]} FCFA</IonLabel>
                        </IonRadio>
                      </IonItem>
                    ))}
                  </IonList>
                </IonRadioGroup>

                <IonText><p style={{ margin: "8px 0 4px", fontWeight: 600 }}>Opérateur</p></IonText>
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
                <IonButton expand="block" disabled={!duree} onClick={() => void payer()}>
                  Payer {duree && cible.montants[duree]} FCFA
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
            <IonText><h2>Abonnement renouvelé</h2></IonText>
            {finAbo && <IonNote>Valable jusqu'au {finAbo}.</IonNote>}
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
