import { ApiError, type CommandeGazLivreur } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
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
import { navigateOutline } from "ionicons/icons";
import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

/** Position du navigateur (web PWA), ou undefined si indisponible/refusée. */
function positionActuelle(): Promise<{ lat: number; lng: number } | undefined> {
  return new Promise((resolve) => {
    if (!navigator.geolocation) return resolve(undefined);
    navigator.geolocation.getCurrentPosition(
      (p) => resolve({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => resolve(undefined),
      { enableHighAccuracy: true, timeout: 6000 },
    );
  });
}

function lienItineraire(lat: number, lng: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lng}`;
}

export function LivreurPage() {
  const { client, claims } = useAuth();
  const [commandes, setCommandes] = useState<CommandeGazLivreur[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [action, setAction] = useState<string | null>(null);

  const charger = useCallback(async () => {
    setErreur(null);
    try {
      const pos = await positionActuelle();
      setCommandes(await client.commandesLivreur(pos));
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

  async function agir(id: string, op: () => Promise<unknown>) {
    setAction(id);
    setErreur(null);
    try {
      await op();
      await charger();
    } catch (err) {
      setErreur(err instanceof ApiError ? err.message : "Action impossible.");
    } finally {
      setAction(null);
    }
  }

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Livraisons</IonTitle>
        </IonToolbar>
      </IonHeader>
      <IonContent>
        <IonRefresher slot="fixed" onIonRefresh={rafraichir}>
          <IonRefresherContent />
        </IonRefresher>

        <div className="ion-padding">
          <IonText>
            <p style={{ margin: 0, opacity: 0.55, fontSize: 13 }}>Livreur</p>
            <h2 style={{ margin: "2px 0 0", fontWeight: 800 }}>{claims?.nom || "livreur"}</h2>
          </IonText>
          {erreur && <IonNote color="danger" style={{ display: "block", marginTop: 8 }}>{erreur}</IonNote>}
        </div>

        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
        ) : commandes.length === 0 ? (
          <div className="ion-padding ion-text-center">
            <IonText color="medium"><p>Aucune commande à livrer pour le moment.</p></IonText>
          </div>
        ) : (
          commandes.map((c) => (
            <IonCard key={c.id}>
              <IonCardHeader>
                <IonCardSubtitle>{c.domicile || "Domicile"}</IonCardSubtitle>
                <IonCardTitle style={{ fontSize: "1.1rem" }}>
                  {c.client} — {c.format_libelle} ×{c.quantite}
                </IonCardTitle>
              </IonCardHeader>
              <IonCardContent>
                <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 10 }}>
                  <IonBadge color={c.statut === "en_cours" ? "warning" : "primary"}>{c.statut_libelle}</IonBadge>
                  {c.a_encaisser > 0
                    ? <IonNote color="danger">à encaisser {c.a_encaisser} FCFA</IonNote>
                    : <IonNote color="success">prépayée</IonNote>}
                </div>
                {c.depot && <IonNote style={{ display: "block", marginBottom: 8 }}>Dépôt : {c.depot}</IonNote>}

                <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                  <IonButton size="small" fill="outline" href={lienItineraire(c.lat, c.lng)} target="_blank">
                    <IonIcon slot="start" icon={navigateOutline} />Itinéraire
                  </IonButton>
                  {c.statut === "a_livrer" && !c.a_moi && (
                    <IonButton size="small" disabled={action === c.id}
                      onClick={() => void agir(c.id, () => client.prendreCommande(c.id))}>
                      Prendre
                    </IonButton>
                  )}
                  {c.statut === "a_livrer" && c.a_moi && (
                    <IonButton size="small" fill="outline" disabled={action === c.id}
                      onClick={() => void agir(c.id, () => client.enleverAuDepot(c.id, c.depot_id ?? undefined))}>
                      Enlever au dépôt
                    </IonButton>
                  )}
                  {c.statut === "en_cours" && (
                    <IonButton size="small" color="success" disabled={action === c.id}
                      onClick={() => void agir(c.id, () => client.livrerCommande(c.id))}>
                      {c.a_encaisser > 0 ? `Livrer · encaisser ${c.a_encaisser} FCFA` : "Livrer"}
                    </IonButton>
                  )}
                </div>
              </IonCardContent>
            </IonCard>
          ))
        )}
      </IonContent>
    </IonPage>
  );
}
