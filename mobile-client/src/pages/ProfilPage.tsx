import { type AbsenceResume, ApiError } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonListHeader,
  IonNote,
  IonPage,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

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
    <IonPage>
      <IonHeader>
        <IonToolbar><IonTitle>Profil</IonTitle></IonToolbar>
      </IonHeader>
      <IonContent className="ion-padding">
        <div style={{ textAlign: "center", padding: "18px 0 8px" }}>
          <div
            style={{
              width: 76, height: 76, margin: "0 auto 12px", borderRadius: "50%",
              background: "var(--eco-grad)", display: "grid", placeItems: "center",
              fontFamily: "Sora, sans-serif", fontWeight: 800, fontSize: 28, color: "#fff",
              boxShadow: "0 10px 26px rgba(242,106,27,.35)",
            }}
          >
            {(claims?.nom || "C").trim().slice(0, 2).toUpperCase()}
          </div>
          <h2 style={{ margin: 0, fontWeight: 800 }}>{claims?.nom || "Client"}</h2>
          <p style={{ margin: "2px 0 0", opacity: 0.55, textTransform: "capitalize" }}>
            {claims?.role}
            {claims?.ville_nom ? ` · ${claims.ville_nom}` : ""}
          </p>
        </div>

        {!estClient && (
          <IonNote color="warning" style={{ display: "block", padding: "0 16px 12px" }}>
            Ce compte n'est pas un compte client : certaines fonctions peuvent être indisponibles.
          </IonNote>
        )}

        {estClient && (
          <IonList inset>
            <IonListHeader><IonLabel>Mes absences signalées</IonLabel></IonListHeader>
            {chargement ? (
              <div style={{ textAlign: "center", padding: 16 }}><IonSpinner name="crescent" /></div>
            ) : erreur ? (
              <IonItem><IonNote color="danger">{erreur}</IonNote></IonItem>
            ) : absences.length === 0 ? (
              <IonItem><IonNote color="medium">Aucune absence signalée.</IonNote></IonItem>
            ) : (
              absences.map((a) => (
                <IonItem key={a.id}>
                  <IonLabel>
                    <h3>{a.debut} → {a.fin}</h3>
                    {a.motif && <p>{a.motif}</p>}
                  </IonLabel>
                  <IonBadge slot="end" color={a.confirmee ? "success" : "warning"}>
                    {a.confirmee ? "appliquée" : "en attente"}
                  </IonBadge>
                </IonItem>
              ))
            )}
          </IonList>
        )}

        <div className="ion-padding">
          <IonButton expand="block" color="danger" fill="outline" onClick={() => void seDeconnecter()}>
            Se déconnecter
          </IonButton>
        </div>
      </IonContent>
    </IonPage>
  );
}
