import { type CollecteResume, type DomicileResume } from "@ecocity/api-client";
import { IonSpinner } from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { EcranClient } from "../components/EcranClient";
import { chargerDomiciles } from "../data/domiciles";
import { useAuth } from "../state/AuthContext";

const LIBELLE: Record<string, string> = {
  planifiee: "À venir",
  effectuee: "Effectuée",
  manquee: "Manquée",
  annulee_ferie: "Férié",
  retiree_absence: "Absence",
};
const TILE: Record<string, string> = {
  planifiee: "tile",
  effectuee: "tile mint",
  manquee: "tile rose",
  annulee_ferie: "tile vio",
  retiree_absence: "tile amb",
};
const CHIP: Record<string, string> = {
  planifiee: "chip or",
  effectuee: "chip ok",
  manquee: "chip bad",
  annulee_ferie: "chip vio",
  retiree_absence: "chip warn",
};

export function ProgrammePage() {
  const { client } = useAuth();
  const [domiciles, setDomiciles] = useState<DomicileResume[]>([]);
  const [choisi, setChoisi] = useState<string | null>(null);
  const [collectes, setCollectes] = useState<CollecteResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [chargeCollectes, setChargeCollectes] = useState(false);

  const charger = useCallback(async () => {
    const r = await chargerDomiciles(client);
    setDomiciles(r.domiciles);
    setChoisi((actuel) => actuel ?? r.domiciles[0]?.domicile_id ?? null);
    setChargement(false);
  }, [client]);

  useEffect(() => {
    void charger();
  }, [charger]);

  useEffect(() => {
    if (!choisi) return;
    setChargeCollectes(true);
    void client
      .programmeDomicile(choisi)
      .then((p) => setCollectes(p.collectes))
      .catch(() => setCollectes([]))
      .finally(() => setChargeCollectes(false));
  }, [choisi, client]);

  const domicile = domiciles.find((d) => d.domicile_id === choisi);

  return (
    <EcranClient salutation="Collecte" titre="Programme" onRefresh={charger}>
      {chargement ? (
        <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
      ) : domiciles.length === 0 ? (
        <div className="card col" style={{ gap: 8, alignItems: "center", textAlign: "center" }}>
          <span className="tile"><i className="ic i-cal" /></span>
          <p className="t2" style={{ fontSize: 13 }}>Aucun domicile à afficher.</p>
        </div>
      ) : (
        <>
          {domiciles.length > 1 && (
            <div className="seg" style={{ width: "100%", overflowX: "auto" }}>
              {domiciles.map((d) => (
                <button
                  key={d.domicile_id}
                  type="button"
                  className={d.domicile_id === choisi ? "on" : ""}
                  onClick={() => setChoisi(d.domicile_id)}
                >
                  {d.repere || d.zone}
                </button>
              ))}
            </div>
          )}

          {domicile && (
            <div className="row" style={{ gap: 10 }}>
              <span className="tile"><i className="ic i-home" /></span>
              <div className="grow">
                <b>{domicile.zone} · {domicile.repere || "domicile"}</b>
                <div className="t3" style={{ fontSize: 12 }}>
                  {domicile.abonnement_fin ? `Abonnement jusqu'au ${domicile.abonnement_fin}` : domicile.statut}
                </div>
              </div>
            </div>
          )}

          <div className="card" style={{ padding: 0 }}>
            {chargeCollectes ? (
              <div style={{ textAlign: "center", padding: 24 }}><IonSpinner name="crescent" /></div>
            ) : collectes.length === 0 ? (
              <div style={{ padding: 18 }} className="t2">Aucune collecte programmée.</div>
            ) : (
              <div className="list" style={{ padding: "0 16px" }}>
                {collectes.map((c, i) => (
                  <div className="li" key={`${c.date}-${i}`}>
                    <span className={TILE[c.statut] ?? "tile"}><i className="ic i-cal" /></span>
                    <div className="grow">
                      <b style={{ display: "block" }}>{c.date}</b>
                      {c.type && c.type !== "normale" && <div className="t3" style={{ fontSize: 12 }}>{c.type}</div>}
                    </div>
                    <span className={CHIP[c.statut] ?? "chip mute"}>{LIBELLE[c.statut] ?? c.statut}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        </>
      )}
    </EcranClient>
  );
}
