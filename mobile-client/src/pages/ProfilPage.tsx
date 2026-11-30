import { type AbsenceResume, ApiError } from "@ecocity/api-client";
import { IonSpinner } from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { EcranClient } from "../components/EcranClient";
import { useAuth } from "../state/AuthContext";

function initiales(nom?: string | null): string {
  const n = (nom || "").trim();
  if (!n) return "EC";
  const mots = n.split(/\s+/).filter(Boolean);
  return (mots.length >= 2 ? mots[0]![0]! + mots[1]![0]! : n.slice(0, 2)).toUpperCase();
}

export function ProfilPage() {
  const { claims, client, seDeconnecter } = useAuth();
  const estClient = claims?.role === "client";
  const [absences, setAbsences] = useState<AbsenceResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    if (!estClient) {
      setChargement(false);
      return;
    }
    setErreur(null);
    try {
      setAbsences(await client.mesAbsences());
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [client, estClient]);

  useEffect(() => {
    void charger();
  }, [charger]);

  return (
    <EcranClient salutation="Mon compte" titre="Profil" onRefresh={estClient ? charger : undefined}>
      {/* Carte d'identité */}
      <section className="hero-c sheen" style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <span className="av" style={{ width: 60, height: 60, borderRadius: 18, fontSize: 20 }}>
          {initiales(claims?.nom)}
        </span>
        <div className="grow">
          <div style={{ font: "600 20px var(--f-d)" }}>{claims?.nom || "Client"}</div>
          <div className="t2" style={{ fontSize: 13, textTransform: "capitalize" }}>
            {claims?.role}{claims?.ville_nom ? ` · ${claims.ville_nom}` : ""}
          </div>
        </div>
      </section>

      {!estClient && (
        <div className="alert or">
          <span className="tile"><i className="ic i-warn" /></span>
          <div className="grow t2" style={{ fontSize: 13 }}>
            Ce compte n'est pas un compte client : certaines fonctions peuvent être indisponibles.
          </div>
        </div>
      )}

      {estClient && (
        <>
          <div className="row sp">
            <h3 style={{ fontSize: 17 }}>Mes absences signalées</h3>
            <small className="t3">{absences.length}</small>
          </div>

          {chargement ? (
            <div style={{ textAlign: "center", padding: 16 }}><IonSpinner name="crescent" /></div>
          ) : erreur ? (
            <div className="alert rose"><div className="grow t2" style={{ fontSize: 13 }}>{erreur}</div></div>
          ) : absences.length === 0 ? (
            <div className="card col" style={{ gap: 8, alignItems: "center", textAlign: "center" }}>
              <span className="tile vio"><i className="ic i-calx" /></span>
              <p className="t2" style={{ fontSize: 13 }}>Aucune absence signalée.</p>
            </div>
          ) : (
            <div className="card" style={{ padding: 0 }}>
              <div className="list" style={{ padding: "0 16px" }}>
                {absences.map((a) => (
                  <div className="li" key={a.id}>
                    <span className="tile vio"><i className="ic i-calx" /></span>
                    <div className="grow">
                      <b style={{ display: "block" }}>{a.debut} → {a.fin}</b>
                      {a.motif && <div className="t3" style={{ fontSize: 12 }}>{a.motif}</div>}
                    </div>
                    <span className={a.confirmee ? "chip ok" : "chip warn"}>
                      {a.confirmee ? "appliquée" : "en attente"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      <button type="button" className="btn danger" style={{ width: "100%", justifyContent: "center", marginTop: 8 }} onClick={() => void seDeconnecter()}>
        <i className="ic i-logout" />Se déconnecter
      </button>
    </EcranClient>
  );
}
