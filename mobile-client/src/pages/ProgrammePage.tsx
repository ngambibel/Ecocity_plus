import { type CollecteResume, type DomicileResume } from "@ecocity/api-client";
import { IonSpinner } from "@ionic/react";
import { useCallback, useEffect, useMemo, useState } from "react";

import { EcranClient } from "../components/EcranClient";
import { chargerDomiciles } from "../data/domiciles";
import { useAuth } from "../state/AuthContext";

const JOURS_COURTS = ["DIM", "LUN", "MAR", "MER", "JEU", "VEN", "SAM"];
const ENTETES = ["L", "M", "M", "J", "V", "S", "D"];

/** Classe de case calendrier selon le statut de la collecte ce jour-là. */
const CLASSE_STATUT: Record<string, string> = {
  effectuee: "done",
  planifiee: "plan",
  annulee_ferie: "fer",
  manquee: "miss",
  retiree_absence: "abs",
};
const LIBELLE: Record<string, string> = {
  planifiee: "À venir",
  effectuee: "Effectuée",
  manquee: "Manquée",
  annulee_ferie: "Jour férié",
  retiree_absence: "Absence",
};

/** Clé « AAAA-MM-JJ » d'une date locale (même format que les collectes). */
function cle(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
function majuscule(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}
/** Parse « AAAA-MM-JJ » en Date locale (sans décalage de fuseau). */
function enDate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y!, (m ?? 1) - 1, d ?? 1);
}

export function ProgrammePage() {
  const { client } = useAuth();
  const [domiciles, setDomiciles] = useState<DomicileResume[]>([]);
  const [choisi, setChoisi] = useState<string | null>(null);
  const [collectes, setCollectes] = useState<CollecteResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [chargeCollectes, setChargeCollectes] = useState(false);
  const [mois, setMois] = useState<{ y: number; m: number }>(() => {
    const n = new Date();
    return { y: n.getFullYear(), m: n.getMonth() };
  });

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
      .then((p) => {
        setCollectes(p.collectes);
        // Positionne le calendrier sur le mois de la prochaine collecte (ou de la 1re).
        const auj = cle(new Date());
        const ref = p.collectes.find((c) => c.statut === "planifiee" && c.date >= auj) ?? p.collectes[0];
        if (ref) {
          const d = enDate(ref.date);
          setMois({ y: d.getFullYear(), m: d.getMonth() });
        }
      })
      .catch(() => setCollectes([]))
      .finally(() => setChargeCollectes(false));
  }, [choisi, client]);

  const domicile = domiciles.find((d) => d.domicile_id === choisi);
  const auj = cle(new Date());

  // Index date → statut pour un accès O(1) lors du rendu des cases.
  const parJour = useMemo(() => {
    const m = new Map<string, string>();
    for (const c of collectes) m.set(c.date, c.statut);
    return m;
  }, [collectes]);

  // 42 cases (6 semaines), à partir du lundi qui précède le 1er du mois.
  const cases = useMemo(() => {
    const premier = new Date(mois.y, mois.m, 1);
    const decalLundi = (premier.getDay() + 6) % 7; // Lundi = 0
    const debut = new Date(mois.y, mois.m, 1 - decalLundi);
    return Array.from({ length: 42 }, (_, i) => {
      const d = new Date(debut.getFullYear(), debut.getMonth(), debut.getDate() + i);
      const dansMois = d.getMonth() === mois.m;
      const k = cle(d);
      const statut = parJour.get(k);
      let classe = "";
      if (!dansMois) classe = "o";
      else classe = [statut ? CLASSE_STATUT[statut] ?? "" : "", k === auj ? "today" : ""].filter(Boolean).join(" ");
      return { jour: d.getDate(), classe };
    });
  }, [mois, parJour, auj]);

  const faites = collectes.filter((c) => c.statut === "effectuee").length;
  const prochains = collectes
    .filter((c) => c.statut === "planifiee" && c.date >= auj)
    .sort((a, b) => a.date.localeCompare(b.date))
    .slice(0, 5);

  const titreMois = majuscule(
    new Date(mois.y, mois.m, 1).toLocaleDateString("fr-FR", { month: "long", year: "numeric" }),
  );
  const decaler = (delta: number) =>
    setMois(({ y, m }) => {
      const d = new Date(y, m + delta, 1);
      return { y: d.getFullYear(), m: d.getMonth() };
    });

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
                <button key={d.domicile_id} type="button" className={d.domicile_id === choisi ? "on" : ""} onClick={() => setChoisi(d.domicile_id)}>
                  {d.repere || d.zone}
                </button>
              ))}
            </div>
          )}

          {/* Carte calendrier */}
          <section className="card col" style={{ gap: 14 }}>
            <div className="row sp">
              <div>
                <h3 style={{ fontSize: 17 }}>{titreMois}</h3>
                {domicile && (
                  <small className="t3">
                    {domicile.zone} · {domicile.repere || "domicile"}
                    {domicile.abonnement_fin ? ` · jusqu'au ${domicile.abonnement_fin}` : ""}
                  </small>
                )}
              </div>
              <div className="calnav">
                <span className="chip ok nd">{faites} / {collectes.length}</span>
                <button type="button" aria-label="Mois précédent" onClick={() => decaler(-1)}><i className="ic i-chev" style={{ transform: "rotate(180deg)", width: 16, height: 16 }} /></button>
                <button type="button" aria-label="Mois suivant" onClick={() => decaler(1)}><i className="ic i-chev" style={{ width: 16, height: 16 }} /></button>
              </div>
            </div>

            {chargeCollectes ? (
              <div style={{ textAlign: "center", padding: 24 }}><IonSpinner name="crescent" /></div>
            ) : (
              <>
                <div className="cal">
                  {ENTETES.map((j, i) => <span className="h" key={`h${i}`}>{j}</span>)}
                  {cases.map((c, i) => <span className={c.classe} key={i}>{c.jour}</span>)}
                </div>
                <div className="legend">
                  <span><span className="sd" style={{ background: "var(--mint)" }} />Effectuée</span>
                  <span><span className="sd" style={{ background: "var(--or)" }} />Aujourd'hui</span>
                  <span><span className="sd" style={{ boxShadow: "inset 0 0 0 1.5px var(--or2)" }} />Prévue</span>
                  <span><span className="sd" style={{ boxShadow: "inset 0 0 0 1.5px var(--vio)" }} />Férié</span>
                </div>
              </>
            )}
          </section>

          {/* Prochains passages */}
          <h3 style={{ fontSize: 16 }}>Prochains passages</h3>
          {prochains.length === 0 ? (
            <div className="card flat row" style={{ gap: 12 }}>
              <span className="tile"><i className="ic i-cal" /></span>
              <div className="grow t2" style={{ fontSize: 13 }}>Aucun passage à venir pour le moment.</div>
            </div>
          ) : (
            <div className="col" style={{ gap: 10 }}>
              {prochains.map((c, i) => {
                const d = enDate(c.date);
                return (
                  <div className={"opt" + (i === 0 ? " on" : "")} key={c.date}>
                    <div className="col" style={{ gap: 0, width: 46, alignItems: "center" }}>
                      <small className={"mono " + (i === 0 ? "tor" : "t3")}>{JOURS_COURTS[d.getDay()]}</small>
                      <b className="num" style={{ font: "600 22px var(--f-d)" }}>{d.getDate()}</b>
                    </div>
                    <div className="grow">
                      <b>{i === 0 ? "Prochaine collecte" : "Collecte"}</b>
                      <div className="t3" style={{ fontSize: 12.5 }}>
                        {majuscule(d.toLocaleDateString("fr-FR", { day: "numeric", month: "long" }))}
                        {c.type && c.type !== "normale" ? ` · ${c.type}` : ""}
                      </div>
                    </div>
                    {i === 0 && <i className="ic i-bell tor" />}
                  </div>
                );
              })}
            </div>
          )}

          {collectes.some((c) => c.statut === "annulee_ferie" || c.statut === "retiree_absence") && (
            <div className="legend" style={{ marginTop: 2 }}>
              <span><span className="sd" style={{ boxShadow: "inset 0 0 0 1.5px var(--rose)" }} />Manquée</span>
              <span><span className="sd" style={{ boxShadow: "inset 0 0 0 1.5px var(--amber)" }} />Absence</span>
            </div>
          )}
        </>
      )}
    </EcranClient>
  );
}
