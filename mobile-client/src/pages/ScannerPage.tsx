import { ApiError } from "@ecocity/api-client";
import { useState } from "react";

import { EcranClient } from "../components/EcranClient";
import { type CibleRenouvellement, RenouvelerModal } from "../components/RenouvelerModal";
import { ScanIndisponible, scannerQr } from "../native/qr";
import { useAuth } from "../state/AuthContext";

export function ScannerPage() {
  const { client } = useAuth();
  const [erreur, setErreur] = useState<string | null>(null);
  const [saisie, setSaisie] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [manuel, setManuel] = useState(false);
  const [cible, setCible] = useState<CibleRenouvellement | null>(null);

  async function resoudre(jeton: string) {
    const d = await client.resoudreQr(jeton);
    setCible({ domicile_id: d.domicile_id, repere: d.repere, montants: d.montants, origine: "scan_qr" });
  }

  async function scanner() {
    setErreur(null);
    setEnCours(true);
    try {
      const jeton = await scannerQr();
      if (!jeton) return;
      await resoudre(jeton);
    } catch (err) {
      if (err instanceof ScanIndisponible) {
        setErreur(`${err.message} Tu peux saisir le code à la main.`);
        setManuel(true);
      } else if (err instanceof ApiError) {
        setErreur("QR non reconnu.");
      } else {
        setErreur("Scan impossible.");
      }
    } finally {
      setEnCours(false);
    }
  }

  async function valyderSaisie(e: React.FormEvent) {
    e.preventDefault();
    if (!saisie.trim()) return;
    setErreur(null);
    setEnCours(true);
    try {
      await resoudre(saisie.trim());
    } catch (err) {
      setErreur(err instanceof ApiError ? "Code non reconnu." : "Résolution impossible.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <EcranClient salutation="Renouveler" titre="Scanner le QR" narrow>
      <p className="t2" style={{ fontSize: 13.5, marginTop: -4 }}>
        Vise le QR collé sur ta poubelle : il ouvre directement le renouvellement de ce domicile.
      </p>

      <div className="scan">
        <div className="frame"><i /><i /><i /><i /></div>
        <div className="line" />
      </div>

      {erreur && (
        <div className="alert rose"><span className="tile rose"><i className="ic i-warn" /></span>
          <div className="grow t2" style={{ fontSize: 13 }}>{erreur}</div>
        </div>
      )}

      <button type="button" className="btn pri lg" style={{ width: "100%", justifyContent: "center" }} disabled={enCours} onClick={() => void scanner()}>
        <i className="ic i-qr" />{enCours ? "Scan en cours…" : "Scanner le QR"}
      </button>

      {!manuel ? (
        <button type="button" className="btn ghost" style={{ width: "100%", justifyContent: "center" }} onClick={() => setManuel(true)}>
          Saisir le code à la main
        </button>
      ) : (
        <form onSubmit={valyderSaisie} className="col" style={{ gap: 8 }}>
          <label className="lbl">Code du QR</label>
          <div className="inp">
            <i className="ic i-qr" />
            <input value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Colle ou saisis le code" autoCapitalize="none" autoCorrect="off" />
          </div>
          <button type="submit" className="btn" style={{ width: "100%", justifyContent: "center" }} disabled={enCours || !saisie.trim()}>
            Valider le code
          </button>
        </form>
      )}

      <RenouvelerModal
        cible={cible}
        onFermer={() => {
          setCible(null);
          setSaisie("");
        }}
      />
    </EcranClient>
  );
}
