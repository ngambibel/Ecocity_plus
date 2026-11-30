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
  IonModal,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { checkmarkCircle, closeCircle } from "ionicons/icons";
import { useCallback, useEffect, useRef, useState } from "react";

import { ChampTelephone } from "./ChampTelephone";
import { useAuth } from "../state/AuthContext";

export interface CibleRenouvellement {
  domicile_id: string;
  repere: string;
  montants: MontantsRenouvellement;
  origine?: "bouton" | "scan_qr";
}

type Phase = "choix" | "attente" | "confirme" | "echoue";

const OPERATEURS: { valeur: Operateur; libelle: string; logo: string }[] = [
  { valeur: "mtn", libelle: "MTN MoMo", logo: "/mtn.jpeg" },
  { valeur: "orange", libelle: "Orange Money", logo: "/orange.jpeg" },
];

/** Numéro plausible (même règle E.164 que le backend). */
function numeroValide(e164: string): boolean {
  return /^\+?[1-9]\d{7,14}$/.test(e164);
}

export function RenouvelerModal({
  cible,
  onFermer,
}: {
  cible: CibleRenouvellement | null;
  onFermer: (renouvele: boolean) => void;
}) {
  const { client, telephone } = useAuth();
  const [phase, setPhase] = useState<Phase>("choix");
  const [duree, setDuree] = useState<string>("");
  const [operateur, setOperateur] = useState<Operateur>("mtn");
  const [payeur, setPayeur] = useState<string>(telephone ?? "");
  const [erreur, setErreur] = useState<string | null>(null);
  const [reference, setReference] = useState<string>("");
  const [finAbo, setFinAbo] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval>>();

  const durees = cible ? Object.keys(cible.montants) : [];

  const reinit = useCallback(() => {
    setPhase("choix");
    setDuree("");
    setOperateur("mtn");
    setPayeur(telephone ?? "");
    setErreur(null);
    setReference("");
    setFinAbo(null);
    if (timer.current) clearInterval(timer.current);
  }, [telephone]);

  // Sélectionne la première durée par défaut à l'ouverture.
  useEffect(() => {
    if (cible && durees.length && !duree) setDuree(durees[0]!);
  }, [cible, durees, duree]);

  // Prérenseigne le payeur avec le numéro du compte dès qu'il est connu.
  useEffect(() => {
    if (telephone && !payeur) setPayeur(telephone);
  }, [telephone, payeur]);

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
    if (!numeroValide(payeur)) {
      setErreur("Entre un numéro Mobile Money valide (ex. 6 12 34 56 78).");
      return;
    }
    setPhase("attente");
    try {
      const r = await client.renouveler({
        domicile_id: cible!.domicile_id,
        duree_mois: Number(duree),
        operateur,
        payeur,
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
      <IonContent>
        <main className="cmain" style={{ paddingBottom: 32 }}>
          <div className="row" style={{ gap: 10 }}>
            <span className="tile"><i className="ic i-home" /></span>
            <div className="grow"><b>{cible.repere || "Mon domicile"}</b>
              <div className="t3" style={{ fontSize: 12 }}>Renouvellement de l'abonnement</div>
            </div>
          </div>

          {phase === "choix" && (
            <>
              {durees.length === 0 ? (
                <div className="alert rose"><div className="grow t2" style={{ fontSize: 13 }}>Aucun tarif validé pour ce domicile.</div></div>
              ) : (
                <>
                  <div className="lbl">Durée</div>
                  <div className="col" style={{ gap: 10 }}>
                    {durees.map((d) => (
                      <button key={d} type="button" className={"opt cardbtn" + (duree === d ? " on" : "")} onClick={() => setDuree(d)}>
                        <span className="radio" />
                        <div className="grow"><b>{d} mois</b></div>
                        <b className="num">{cible.montants[d]?.toLocaleString("fr-FR")} FCFA</b>
                      </button>
                    ))}
                  </div>

                  <div className="lbl" style={{ marginTop: 6 }}>Opérateur Mobile Money</div>
                  <div className="g c2" style={{ gap: 10 }}>
                    {OPERATEURS.map((o) => (
                      <button key={o.valeur} type="button" className={"opt cardbtn" + (operateur === o.valeur ? " on" : "")} style={{ flexDirection: "column", alignItems: "center", gap: 8, textAlign: "center" }} onClick={() => setOperateur(o.valeur)}>
                        <img src={o.logo} alt={o.libelle} style={{ width: 54, height: 54, borderRadius: 14, objectFit: "cover" }} />
                        <b style={{ fontSize: 13 }}>{o.libelle}</b>
                      </button>
                    ))}
                  </div>

                  <div className="lbl" style={{ marginTop: 6 }}>Numéro Mobile Money à débiter</div>
                  <ChampTelephone label="" defaultE164={telephone} onChange={setPayeur} />
                  <div className="hint" style={{ marginTop: -4 }}>
                    Une demande de validation sera envoyée à ce numéro. Par défaut, c'est le numéro de ton compte — tu peux le modifier pour payer avec un autre.
                  </div>

                  {erreur && <div className="alert rose"><div className="grow t2" style={{ fontSize: 13 }}>{erreur}</div></div>}

                  <button type="button" className="btn pri lg" style={{ width: "100%", justifyContent: "center", marginTop: 4 }} disabled={!duree || !numeroValide(payeur)} onClick={() => void payer()}>
                    <i className="ic i-wallet" />Payer {duree && cible.montants[duree] ? `${cible.montants[duree]!.toLocaleString("fr-FR")} FCFA` : ""}
                  </button>
                </>
              )}
            </>
          )}

          {phase === "attente" && (
            <div style={{ textAlign: "center", marginTop: 40 }}>
              <IonSpinner name="crescent" />
              <h2 style={{ fontSize: 18, marginTop: 12 }}>Validez le paiement sur votre téléphone</h2>
              <p className="t2" style={{ fontSize: 13 }}>
                Une demande Mobile Money a été envoyée au <b className="num">{payeur}</b>. Confirme-la (SMS/USSD).
              </p>
            </div>
          )}

          {phase === "confirme" && (
            <div style={{ textAlign: "center", marginTop: 40 }}>
              <IonIcon icon={checkmarkCircle} color="success" style={{ fontSize: 64 }} />
              <h2 style={{ fontSize: 18, marginTop: 8 }}>Abonnement renouvelé</h2>
              {finAbo && <p className="t2">Valable jusqu'au {finAbo}.</p>}
              <button type="button" className="btn pri" style={{ width: "100%", justifyContent: "center", marginTop: 16 }} onClick={() => fermer(true)}>Terminer</button>
            </div>
          )}

          {phase === "echoue" && (
            <div style={{ textAlign: "center", marginTop: 40 }}>
              <IonIcon icon={closeCircle} color="danger" style={{ fontSize: 64 }} />
              <h2 style={{ fontSize: 18, marginTop: 8 }}>Paiement échoué</h2>
              <p className="t2" style={{ fontSize: 13 }}>Vérifie le numéro et réessaie.</p>
              <button type="button" className="btn" style={{ width: "100%", justifyContent: "center", marginTop: 16 }} onClick={() => setPhase("choix")}>Réessayer</button>
            </div>
          )}
        </main>
      </IonContent>
    </IonModal>
  );
}
