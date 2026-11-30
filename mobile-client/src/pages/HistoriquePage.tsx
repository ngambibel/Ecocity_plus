import { type PaiementResume } from "@ecocity/api-client";
import { IonSpinner } from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { EcranClient } from "../components/EcranClient";
import { useAuth } from "../state/AuthContext";

const CHIP: Record<string, string> = {
  confirme: "chip ok",
  echoue: "chip bad",
  en_attente: "chip warn",
};
const LIBELLE: Record<string, string> = {
  confirme: "Confirmé",
  echoue: "Échoué",
  en_attente: "En attente",
};

export function HistoriquePage() {
  const { client } = useAuth();
  const [paiements, setPaiements] = useState<PaiementResume[]>([]);
  const [chargement, setChargement] = useState(true);

  const charger = useCallback(async () => {
    try {
      setPaiements(await client.historiquePaiements());
    } catch {
      setPaiements([]);
    } finally {
      setChargement(false);
    }
  }, [client]);

  useEffect(() => {
    void charger();
  }, [charger]);

  const confirmes = paiements.filter((p) => p.statut === "confirme");
  const total = confirmes.reduce((s, p) => s + (p.montant || 0), 0);

  return (
    <EcranClient salutation="Historique" titre="Paiements & reçus" onRefresh={charger}>
      {chargement ? (
        <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
      ) : (
        <>
          <section className="hero-c sheen">
            <small className="t2" style={{ display: "block" }}>Total réglé (confirmé)</small>
            <div className="big" style={{ marginTop: 6 }}>
              {total.toLocaleString("fr-FR")} <span style={{ fontSize: 20 }}>FCFA</span>
            </div>
            <p className="t2" style={{ marginTop: 8, fontSize: 13 }}>
              {confirmes.length} paiement{confirmes.length > 1 ? "s" : ""} confirmé{confirmes.length > 1 ? "s" : ""}.
            </p>
          </section>

          <div className="row sp">
            <h3 style={{ fontSize: 17 }}>Mes paiements</h3>
            <small className="t3">{paiements.length}</small>
          </div>

          {paiements.length === 0 ? (
            <div className="card col" style={{ gap: 8, alignItems: "center", textAlign: "center" }}>
              <span className="tile cy"><i className="ic i-wallet" /></span>
              <p className="t2" style={{ fontSize: 13 }}>Aucun paiement pour le moment.</p>
            </div>
          ) : (
            <div className="card" style={{ padding: 0 }}>
              <div className="list" style={{ padding: "0 16px" }}>
                {paiements.map((p) => (
                  <div className="li" key={p.reference}>
                    <span className="tile"><i className="ic i-wallet" /></span>
                    <div className="grow">
                      <b style={{ display: "block" }}>
                        {p.montant.toLocaleString("fr-FR")} FCFA · {p.duree_mois} mois
                      </b>
                      <div className="t3" style={{ fontSize: 12 }}>
                        {p.date?.slice(0, 10)} · {p.moyen}{p.operateur ? ` (${p.operateur})` : ""}
                      </div>
                    </div>
                    <span className={CHIP[p.statut] ?? "chip mute"}>{LIBELLE[p.statut] ?? p.statut}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </EcranClient>
  );
}
