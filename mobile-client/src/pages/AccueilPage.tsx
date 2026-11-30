import { ApiError, type CollecteResume, type DomicileResume } from "@ecocity/api-client";
import { IonSpinner } from "@ionic/react";
import { type CSSProperties, useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { type CibleAbsence, AbsenceModal } from "../components/AbsenceModal";
import { BouteilleGaz } from "../components/BouteilleGaz";
import { type CibleGaz, CommanderGazModal } from "../components/CommanderGazModal";
import { EcranClient } from "../components/EcranClient";
import { InstallerPWA } from "../components/InstallerPWA";
import { ProgrammeModal } from "../components/ProgrammeModal";
import { QrModal } from "../components/QrModal";
import { type CibleRenouvellement, RenouvelerModal } from "../components/RenouvelerModal";
import { VerifierTelephone } from "../components/VerifierTelephone";
import { chargerDomiciles } from "../data/domiciles";
import { useAuth } from "../state/AuthContext";

/** Commande de gaz « en cours de traitement » (ni livrée ni annulée). */
const STATUTS_GAZ_OUVERTS = new Set(["en_attente_paiement", "a_livrer", "en_cours"]);

const GRAD = "linear-gradient(135deg,#FFB547 0%,#FF8A3D 30%,#F26A1B 62%,#C2410C 100%)";

function majuscule(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

function dateDuJour(): string {
  return majuscule(
    new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" }),
  );
}

function dateCourte(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return majuscule(d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "short" }));
}

/** Jours restants avant la fin d'abonnement (null si inconnu). */
function joursRestants(fin: string | null): number | null {
  if (!fin) return null;
  const f = new Date(fin);
  if (Number.isNaN(f.getTime())) return null;
  const ms = f.getTime() - Date.now();
  return Math.max(0, Math.ceil(ms / 86_400_000));
}

function chipStatut(statut: string): string {
  if (statut === "actif") return "chip ok";
  if (statut === "suspendu") return "chip bad";
  return "chip warn";
}

export function AccueilPage() {
  const { client, claims } = useAuth();
  const [domiciles, setDomiciles] = useState<DomicileResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [horsLigne, setHorsLigne] = useState(false);
  const [gazOuverts, setGazOuverts] = useState<Set<string>>(new Set());
  const [prochaine, setProchaine] = useState<{ id: string; collecte: CollecteResume } | null>(null);

  const [programme, setProgramme] = useState<{ id: string; repere: string } | null>(null);
  const [cible, setCible] = useState<CibleRenouvellement | null>(null);
  const [absence, setAbsence] = useState<CibleAbsence | null>(null);
  const [gaz, setGaz] = useState<CibleGaz | null>(null);
  const [qrDomicile, setQrDomicile] = useState<DomicileResume | null>(null);

  const charger = useCallback(async () => {
    setErreur(null);
    try {
      const r = await chargerDomiciles(client);
      setDomiciles(r.domiciles);
      setHorsLigne(r.horsLigne);

      if (!r.horsLigne) {
        // Commandes de gaz ouvertes → on désactive le bouton « Commander » du domicile.
        try {
          const commandes = await client.mesCommandesGaz();
          setGazOuverts(
            new Set(
              commandes
                .filter((c) => STATUTS_GAZ_OUVERTS.has(c.statut))
                .map((c) => c.domicile_id),
            ),
          );
        } catch {
          /* non bloquant */
        }
        // Prochaine collecte du domicile principal (1er domicile actif).
        const principal = r.domiciles.find((d) => d.statut === "actif") ?? r.domiciles[0];
        if (principal) {
          try {
            const p = await client.programmeDomicile(principal.domicile_id);
            const suiv = p.collectes.find((c) => c.statut === "planifiee") ?? p.collectes[0];
            setProchaine(suiv ? { id: principal.domicile_id, collecte: suiv } : null);
          } catch {
            setProchaine(null);
          }
        }
      }
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [client]);

  useEffect(() => {
    void charger();
  }, [charger]);

  const principal = domiciles.find((d) => d.statut === "actif") ?? domiciles[0];

  return (
    <EcranClient salutation={dateDuJour()} titre={`Bonjour ${(claims?.nom || "").split(" ")[0] || "👋"}`} onRefresh={charger}>
      <InstallerPWA />

      {horsLigne && (
        <div className="alert or">
          <span className="tile"><i className="ic i-warn" /></span>
          <div className="grow"><b style={{ fontSize: 13.5 }}>Hors ligne</b>
            <div className="t2" style={{ fontSize: 12.5 }}>Ton QR reste accessible. Les données seront à jour au retour du réseau.</div>
          </div>
        </div>
      )}
      {erreur && (
        <div className="alert rose"><span className="tile rose"><i className="ic i-warn" /></span>
          <div className="grow t2" style={{ fontSize: 13 }}>{erreur}</div>
        </div>
      )}

      <VerifierTelephone onVerifie={() => void charger()} />

      {chargement ? (
        <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
      ) : domiciles.length === 0 ? (
        <div className="card col" style={{ gap: 12, alignItems: "center", textAlign: "center" }}>
          <span className="tile amb" style={{ width: 54, height: 54 }}><i className="ic i-qr" /></span>
          <b style={{ fontSize: 16 }}>Aucun domicile</b>
          <p className="t2" style={{ fontSize: 13 }}>Scanne le QR de ta poubelle pour commencer.</p>
          <Link className="btn pri" to="/scanner"><i className="ic i-qr" />Scanner</Link>
        </div>
      ) : (
        <>
          {/* Hero : domicile principal + prochaine collecte */}
          {principal && (
            <section className="hero-c sheen">
              <div className="row sp">
                <span className="pill"><i className="ic i-pin tor" style={{ width: 14, height: 14 }} />{principal.zone} · {principal.repere || "domicile"}</span>
                <span className={chipStatut(principal.statut)}>{principal.statut}</span>
              </div>
              {prochaine && prochaine.id === principal.domicile_id ? (
                <>
                  <small className="t2" style={{ display: "block", marginTop: 18 }}>Prochaine collecte</small>
                  <div className="big" style={{ marginTop: 6 }}>{dateCourte(prochaine.collecte.date)}</div>
                  <p className="t2" style={{ marginTop: 8, fontSize: 13.5 }}>Sors ta poubelle avant 7 h.</p>
                </>
              ) : (
                <>
                  <small className="t2" style={{ display: "block", marginTop: 18 }}>Abonnement de collecte</small>
                  <div className="big" style={{ marginTop: 6 }}>
                    {principal.statut === "actif" ? "Actif" : principal.abonnement_fin ? "À renouveler" : "Inactif"}
                  </div>
                </>
              )}
              {principal.abonnement_fin && (
                <div style={{ marginTop: 18 }}>
                  <div className="row sp" style={{ marginBottom: 8 }}>
                    <small className="t2">
                      {joursRestants(principal.abonnement_fin) !== null
                        ? `${joursRestants(principal.abonnement_fin)} jours restants`
                        : "Abonnement"}
                    </small>
                    <small className="num">jusqu'au {principal.abonnement_fin}</small>
                  </div>
                  <div className="bar">
                    <i style={{ width: `${Math.min(100, ((joursRestants(principal.abonnement_fin) ?? 0) / 30) * 100)}%` }} />
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Actions rapides */}
          <div className="qa">
            <button
              type="button"
              className="cardbtn"
              style={{ border: "none", background: "var(--s1)" }}
              disabled={!principal || Object.keys(principal.montants).length === 0}
              onClick={() => principal && setCible({ domicile_id: principal.domicile_id, repere: principal.repere, montants: principal.montants, origine: "bouton" })}
            >
              <span className="tile"><i className="ic i-refresh" /></span>Renouveler
            </button>
            <Link to="/scanner"><span className="tile amb"><i className="ic i-qr" /></span>Scanner</Link>
            <button
              type="button"
              className="cardbtn"
              style={{ border: "none", background: "var(--s1)" }}
              disabled={!principal}
              onClick={() => principal && setAbsence({ domicile_id: principal.domicile_id, repere: principal.repere })}
            >
              <span className="tile rose"><i className="ic i-msg" /></span>Signaler
            </button>
            <Link to="/historique"><span className="tile cy"><i className="ic i-file" /></span>Reçus</Link>
          </div>

          {/* Mes domiciles */}
          <div className="row sp" style={{ marginTop: 4 }}>
            <h3 style={{ fontSize: 17 }}>Mes domiciles</h3>
            <small className="t3">{domiciles.length}</small>
          </div>

          {domiciles.map((d) => {
            const jours = joursRestants(d.abonnement_fin);
            const actif = d.statut === "actif";
            const commandeEnCours = gazOuverts.has(d.domicile_id);
            return (
              <div className="dom" key={d.domicile_id}>
                <div className="row">
                  <span className="tile"><i className="ic i-home" /></span>
                  <div className="grow">
                    <b>{d.zone} · {d.repere || "domicile"}</b>
                    <div className="t3" style={{ fontSize: 12 }}>
                      {Object.keys(d.montants).length > 0
                        ? `dès ${Math.min(...Object.values(d.montants))} FCFA`
                        : d.statut}
                    </div>
                  </div>
                  {jours !== null && (
                    <div className="ring" style={{ width: 52, height: 52, "--p": Math.min(100, (jours / 30) * 100) } as CSSProperties}>
                      <b style={{ fontSize: 12 }}>{jours} j</b>
                    </div>
                  )}
                </div>

                <div className="row sp">
                  <small className={actif ? "t2" : "tamb"}>
                    {d.abonnement_fin ? `Échéance le ${d.abonnement_fin}` : "Pas d'abonnement actif"}
                  </small>
                  <div className="row" style={{ gap: 8 }}>
                    <button type="button" className="btn sm ghost" onClick={() => setProgramme({ id: d.domicile_id, repere: d.repere })}>Programme</button>
                    <button
                      type="button"
                      className="btn sm"
                      disabled={Object.keys(d.montants).length === 0}
                      onClick={() => setCible({ domicile_id: d.domicile_id, repere: d.repere, montants: d.montants, origine: "bouton" })}
                    >Renouveler</button>
                  </div>
                </div>

                {/* Commander du gaz : désactivé si abonnement inactif OU commande déjà en cours */}
                <button
                  type="button"
                  className="cardbtn"
                  disabled={!actif || commandeEnCours}
                  onClick={() => setGaz({ domicile_id: d.domicile_id, repere: d.repere })}
                  style={{
                    marginTop: 4, border: "none", borderRadius: 18, padding: "12px 14px",
                    display: "flex", alignItems: "center", gap: 14, color: actif && !commandeEnCours ? "#1A0A03" : "var(--tx2)",
                    background: actif && !commandeEnCours ? GRAD : "var(--s1)",
                    boxShadow: actif && !commandeEnCours ? "0 12px 28px -10px rgba(242,106,27,.7)" : "none",
                  }}
                >
                  <span style={{
                    flex: "0 0 auto", width: 46, height: 46, borderRadius: 14,
                    background: actif && !commandeEnCours ? "rgba(255,255,255,.22)" : "rgba(255,181,71,.12)",
                    display: "grid", placeItems: "center",
                  }}>
                    <BouteilleGaz size={30} />
                  </span>
                  <span className="grow">
                    <b style={{ display: "block", fontSize: 15 }}>
                      {commandeEnCours ? "Commande de gaz en cours" : "Commander du gaz"}
                    </b>
                    <span style={{ display: "block", fontSize: 12, opacity: 0.9, marginTop: 2 }}>
                      {commandeEnCours
                        ? "Livraison en traitement — une seule à la fois"
                        : actif
                          ? "Bouteille livrée à domicile"
                          : "Abonnement actif requis"}
                    </span>
                  </span>
                  <i className="ic i-chev" style={{ opacity: 0.8 }} />
                </button>

                <div className="row" style={{ gap: 8 }}>
                  <button type="button" className="btn sm ghost" style={{ flex: 1, justifyContent: "center" }} onClick={() => setAbsence({ domicile_id: d.domicile_id, repere: d.repere })}>
                    <i className="ic i-calx" />Absence
                  </button>
                  <button type="button" className="btn sm ghost" style={{ flex: 1, justifyContent: "center" }} onClick={() => setQrDomicile(d)}>
                    <i className="ic i-qr" />Mon QR
                  </button>
                </div>
              </div>
            );
          })}
        </>
      )}

      <ProgrammeModal domicileId={programme?.id ?? null} repere={programme?.repere ?? ""} onFermer={() => setProgramme(null)} />
      <RenouvelerModal cible={cible} onFermer={(renouvele) => { setCible(null); if (renouvele) void charger(); }} />
      <AbsenceModal cible={absence} onFermer={() => setAbsence(null)} />
      <CommanderGazModal cible={gaz} onFermer={(commande) => { setGaz(null); if (commande) void charger(); }} />
      <QrModal domicile={qrDomicile} onFermer={() => setQrDomicile(null)} />
    </EcranClient>
  );
}
