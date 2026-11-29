import { ApiError, type DomicileResume } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonButtons,
  IonCard,
  IonCardContent,
  IonCardHeader,
  IonCardSubtitle,
  IonCardTitle,
  IonContent,
  IonHeader,
  IonIcon,
  IonNote,
  IonPage,
  IonRefresher,
  IonRefresherContent,
  IonSpinner,
  IonText,
  IonTitle,
  IonToolbar,
  type RefresherCustomEvent,
} from "@ionic/react";
import { chevronForward, qrCodeOutline } from "ionicons/icons";
import { useCallback, useEffect, useState } from "react";

import { type CibleAbsence, AbsenceModal } from "../components/AbsenceModal";
import { BouteilleGaz } from "../components/BouteilleGaz";
import { type CibleGaz, CommanderGazModal } from "../components/CommanderGazModal";
import { InstallerPWA } from "../components/InstallerPWA";
import { ProgrammeModal } from "../components/ProgrammeModal";
import { QrModal } from "../components/QrModal";
import { type CibleRenouvellement, RenouvelerModal } from "../components/RenouvelerModal";
import { chargerDomiciles } from "../data/domiciles";
import { ScanIndisponible, scannerQr } from "../native/qr";
import { VerifierTelephone } from "../components/VerifierTelephone";
import { useAuth } from "../state/AuthContext";

export function AccueilPage() {
  const { client, claims } = useAuth();
  const [domiciles, setDomiciles] = useState<DomicileResume[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [programme, setProgramme] = useState<{ id: string; repere: string } | null>(null);
  const [cible, setCible] = useState<CibleRenouvellement | null>(null);
  const [absence, setAbsence] = useState<CibleAbsence | null>(null);
  const [gaz, setGaz] = useState<CibleGaz | null>(null);
  const [qrDomicile, setQrDomicile] = useState<DomicileResume | null>(null);
  const [horsLigne, setHorsLigne] = useState(false);

  const charger = useCallback(async () => {
    setErreur(null);
    try {
      const r = await chargerDomiciles(client);
      setDomiciles(r.domiciles);
      setHorsLigne(r.horsLigne);
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [client]);

  useEffect(() => {
    void charger();
  }, [charger]);

  async function rafraichir(e: RefresherCustomEvent) {
    await charger();
    await e.detail.complete();
  }

  async function scanner() {
    setErreur(null);
    try {
      const jeton = await scannerQr();
      if (!jeton) return;
      const d = await client.resoudreQr(jeton);
      setCible({ domicile_id: d.domicile_id, repere: d.repere, montants: d.montants, origine: "scan_qr" });
    } catch (err) {
      if (err instanceof ScanIndisponible) setErreur(`${err.message} Tu peux saisir le code à la main.`);
      else if (err instanceof ApiError) setErreur("QR non reconnu.");
      else setErreur("Scan impossible.");
    }
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Mes domiciles</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={() => void scanner()} aria-label="Scanner un QR">
              <IonIcon slot="icon-only" icon={qrCodeOutline} />
            </IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>

      <IonContent>
        <IonRefresher slot="fixed" onIonRefresh={rafraichir}>
          <IonRefresherContent />
        </IonRefresher>

        <InstallerPWA />

        <div className="ion-padding">
          <IonText>
            <p style={{ margin: 0, opacity: 0.55, fontSize: 13 }}>Bonjour,</p>
            <h2 style={{ margin: "2px 0 0", fontWeight: 800 }}>{claims?.nom || "client"}</h2>
          </IonText>
          {horsLigne && (
            <IonNote color="warning" style={{ display: "block", marginTop: 8 }}>
              Hors ligne — ton QR reste accessible.
            </IonNote>
          )}
          {erreur && <IonNote color="danger" style={{ display: "block", marginTop: 8 }}>{erreur}</IonNote>}
        </div>

        <VerifierTelephone onVerifie={() => void charger()} />

        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
        ) : domiciles.length === 0 ? (
          <div className="ion-padding ion-text-center">
            <IonText color="medium"><p>Aucun domicile. Scanne le QR de ta poubelle pour commencer.</p></IonText>
          </div>
        ) : (
          domiciles.map((d) => (
            <IonCard key={d.domicile_id}>
              <IonCardHeader>
                <IonCardSubtitle>{d.zone}</IonCardSubtitle>
                <IonCardTitle style={{ fontSize: "1.1rem" }}>{d.repere || "Mon domicile"}</IonCardTitle>
              </IonCardHeader>
              <IonCardContent>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
                  <IonBadge color={d.statut === "actif" ? "success" : d.statut === "suspendu" ? "danger" : "warning"}>
                    {d.statut}
                  </IonBadge>
                  {d.abonnement_fin
                    ? <IonNote>jusqu'au {d.abonnement_fin}</IonNote>
                    : <IonNote color="warning">pas d'abonnement actif</IonNote>}
                </div>
                <div style={{ display: "flex", gap: 8 }}>
                  <IonButton size="small" fill="outline"
                    onClick={() => setProgramme({ id: d.domicile_id, repere: d.repere })}>
                    Programme
                  </IonButton>
                  <IonButton size="small"
                    disabled={Object.keys(d.montants).length === 0}
                    onClick={() => setCible({ domicile_id: d.domicile_id, repere: d.repere, montants: d.montants, origine: "bouton" })}>
                    Renouveler
                  </IonButton>
                  <IonButton size="small" fill="clear"
                    onClick={() => setAbsence({ domicile_id: d.domicile_id, repere: d.repere })}>
                    Absence
                  </IonButton>
                </div>
                <button
                  type="button"
                  disabled={d.statut !== "actif"}
                  onClick={() => setGaz({ domicile_id: d.domicile_id, repere: d.repere })}
                  style={{
                    width: "100%", marginTop: 12, border: "none", borderRadius: 16,
                    padding: "12px 14px", display: "flex", alignItems: "center", gap: 14,
                    textAlign: "left", color: "#fff",
                    cursor: d.statut === "actif" ? "pointer" : "not-allowed",
                    background: d.statut === "actif"
                      ? "linear-gradient(135deg,#ff8a3d 0%,#f26a1b 55%,#c2410c 100%)"
                      : "#2a2430",
                    boxShadow: d.statut === "actif" ? "0 10px 24px rgba(242,106,27,.38)" : "none",
                    opacity: d.statut === "actif" ? 1 : 0.55,
                  }}>
                  <span style={{
                    flex: "0 0 auto", width: 58, height: 58, borderRadius: 14,
                    background: "rgba(255,255,255,.18)", display: "flex",
                    alignItems: "center", justifyContent: "center",
                  }}>
                    <BouteilleGaz size={42} />
                  </span>
                  <span style={{ flex: 1, minWidth: 0 }}>
                    <span style={{ display: "block", fontWeight: 800, fontSize: 18, lineHeight: 1.15 }}>
                      Commander du gaz
                    </span>
                    <span style={{ display: "block", fontSize: 12.5, opacity: 0.9, marginTop: 2 }}>
                      {d.statut === "actif" ? "Bouteille livrée à domicile" : "Abonnement actif requis"}
                    </span>
                  </span>
                  <IonIcon icon={chevronForward} style={{ fontSize: 22, opacity: 0.9, flex: "0 0 auto" }} />
                </button>
                <IonButton
                  size="small" fill="outline" expand="block" style={{ marginTop: 8 }}
                  onClick={() => setQrDomicile(d)}
                >
                  <IonIcon slot="start" icon={qrCodeOutline} />
                  Mon QR
                </IonButton>
              </IonCardContent>
            </IonCard>
          ))
        )}

        <ProgrammeModal
          domicileId={programme?.id ?? null}
          repere={programme?.repere ?? ""}
          onFermer={() => setProgramme(null)}
        />
        <RenouvelerModal
          cible={cible}
          onFermer={(renouvele) => {
            setCible(null);
            if (renouvele) void charger();
          }}
        />
        <AbsenceModal
          cible={absence}
          onFermer={() => setAbsence(null)}
        />
        <CommanderGazModal
          cible={gaz}
          onFermer={() => setGaz(null)}
        />
        <QrModal domicile={qrDomicile} onFermer={() => setQrDomicile(null)} />
      </IonContent>
    </IonPage>
  );
}
