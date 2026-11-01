import { type CollecteResume } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonItem,
  IonLabel,
  IonList,
  IonNote,
  IonModal,
  IonSpinner,
  IonTitle,
  IonToolbar,
} from "@ionic/react";
import { useEffect, useState } from "react";

import { useAuth } from "../state/AuthContext";

const LIBELLE: Record<string, string> = {
  planifiee: "À venir",
  effectuee: "Effectuée",
  manquee: "Manquée",
  annulee_ferie: "Férié",
  retiree_absence: "Absence",
};
const COULEUR: Record<string, string> = {
  planifiee: "medium",
  effectuee: "success",
  manquee: "danger",
  annulee_ferie: "tertiary",
  retiree_absence: "warning",
};

export function ProgrammeModal({
  domicileId,
  repere,
  onFermer,
}: {
  domicileId: string | null;
  repere: string;
  onFermer: () => void;
}) {
  const { client } = useAuth();
  const [collectes, setCollectes] = useState<CollecteResume[]>([]);
  const [chargement, setChargement] = useState(true);

  useEffect(() => {
    if (!domicileId) return;
    setChargement(true);
    void client
      .programmeDomicile(domicileId)
      .then((p) => setCollectes(p.collectes))
      .catch(() => setCollectes([]))
      .finally(() => setChargement(false));
  }, [domicileId, client]);

  return (
    <IonModal isOpen={domicileId !== null} onDidDismiss={onFermer}>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Programme</IonTitle>
          <IonButtons slot="end"><IonButton onClick={onFermer}>Fermer</IonButton></IonButtons>
        </IonToolbar>
      </IonHeader>
      <IonContent>
        <div className="ion-padding"><IonNote>{repere || "Mon domicile"}</IonNote></div>
        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}><IonSpinner name="crescent" /></div>
        ) : (
          <IonList inset>
            {collectes.length === 0 ? (
              <IonItem><IonNote>Aucune collecte programmée.</IonNote></IonItem>
            ) : (
              collectes.map((c, i) => (
                <IonItem key={`${c.date}-${i}`}>
                  <IonLabel>{c.date}{c.type !== "normale" ? ` · ${c.type}` : ""}</IonLabel>
                  <IonBadge slot="end" color={COULEUR[c.statut] ?? "medium"}>
                    {LIBELLE[c.statut] ?? c.statut}
                  </IonBadge>
                </IonItem>
              ))
            )}
          </IonList>
        )}
      </IonContent>
    </IonModal>
  );
}
