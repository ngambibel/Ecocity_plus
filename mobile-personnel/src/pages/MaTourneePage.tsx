import { ApiError, type Arret, type StatutArret, type Tournee } from "@ecocity/api-client";
import {
  IonBadge,
  IonButton,
  IonButtons,
  IonContent,
  IonHeader,
  IonIcon,
  IonItem,
  IonLabel,
  IonList,
  IonListHeader,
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
import { chevronForward, cloudOfflineOutline, logOutOutline } from "ionicons/icons";
import { useCallback, useEffect, useState } from "react";

import { ArretModal } from "../components/ArretModal";
import { ClotureModal } from "../components/ClotureModal";
import { PriseServiceModal } from "../components/PriseServiceModal";
import { SyncBanner } from "../components/SyncBanner";
import { chargerTournee, type SourceTournee } from "../data/tournee";
import { useAuth } from "../state/AuthContext";
import { useSync } from "../state/SyncContext";

/** Date du jour au format AAAA-MM-JJ dans le fuseau de l'appareil. */
function aujourdhuiIso(): string {
  const d = new Date();
  const mois = `${d.getMonth() + 1}`.padStart(2, "0");
  const jour = `${d.getDate()}`.padStart(2, "0");
  return `${d.getFullYear()}-${mois}-${jour}`;
}

const LIBELLE_STATUT: Record<StatutArret, string> = {
  planifiee: "À faire",
  effectuee: "Effectuée",
  manquee: "Manquée",
  annulee_ferie: "Férié",
  retiree_absence: "Absence",
};

const COULEUR_STATUT: Record<StatutArret, string> = {
  planifiee: "medium",
  effectuee: "success",
  manquee: "danger",
  annulee_ferie: "tertiary",
  retiree_absence: "warning",
};

/** Statut local d'un arrêt déduit de la file de synchro (optimiste). */
type StatutLocal = "en_file" | "echec" | null;

function ArretLigne({
  arret,
  statutLocal,
  onTap,
}: {
  arret: Arret;
  statutLocal: StatutLocal;
  onTap?: () => void;
}) {
  const cliquable = arret.statut === "planifiee" && statutLocal !== "en_file" && !!onTap;
  return (
    <IonItem button={cliquable} detail={false} onClick={cliquable ? onTap : undefined}>
      <IonLabel>
        <h2>
          {arret.ordre}. {arret.client}
        </h2>
        <p>
          {arret.repere} · {arret.volume}
        </p>
      </IonLabel>
      {statutLocal === "en_file" ? (
        <IonBadge slot="end" color="warning">
          En file
        </IonBadge>
      ) : statutLocal === "echec" ? (
        <IonBadge slot="end" color="danger">
          Échec
        </IonBadge>
      ) : (
        <IonBadge slot="end" color={COULEUR_STATUT[arret.statut]}>
          {LIBELLE_STATUT[arret.statut]}
        </IonBadge>
      )}
      {cliquable && <IonIcon slot="end" icon={chevronForward} color="medium" />}
    </IonItem>
  );
}

export function MaTourneePage() {
  const { claims, client, seDeconnecter } = useAuth();
  const { operations } = useSync();
  const [tournees, setTournees] = useState<Tournee[]>([]);
  const [source, setSource] = useState<SourceTournee | null>(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);

  const [arretActif, setArretActif] = useState<Arret | null>(null);
  const [priseTournee, setPriseTournee] = useState<Tournee | null>(null);
  const [clotureTournee, setClotureTournee] = useState<Tournee | null>(null);

  const charger = useCallback(async () => {
    setErreur(null);
    try {
      const r = await chargerTournee(client, aujourdhuiIso());
      setTournees(r.tournees);
      setSource(r.source);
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

  // Statut local par collecte, déduit de la file de synchro.
  function statutLocal(collecteId: string): StatutLocal {
    const op = operations.find((o) => o.collecte_id === collecteId);
    if (!op) return null;
    return op.statut === "echec" ? "echec" : "en_file";
  }

  const totalArrets = tournees.reduce((n, t) => n + t.arrets.length, 0);

  return (
    <IonPage>
      <IonHeader>
        <IonToolbar>
          <IonTitle>Ma tournée</IonTitle>
          <IonButtons slot="end">
            <IonButton onClick={() => void seDeconnecter()} aria-label="Se déconnecter">
              <IonIcon slot="icon-only" icon={logOutOutline} />
            </IonButton>
          </IonButtons>
        </IonToolbar>
      </IonHeader>

      <IonContent>
        <IonRefresher slot="fixed" onIonRefresh={rafraichir}>
          <IonRefresherContent />
        </IonRefresher>

        <div className="ion-padding">
          <IonText>
            <p style={{ margin: "0 0 8px", opacity: 0.7 }}>
              Bonjour {claims?.nom || "collecteur"} · {aujourdhuiIso()}
            </p>
          </IonText>
          <SyncBanner />
          {source === "cache" && (
            <IonNote
              color="warning"
              style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 8 }}
            >
              <IonIcon icon={cloudOfflineOutline} />
              Hors ligne — données en cache.
            </IonNote>
          )}
        </div>

        {chargement ? (
          <div style={{ textAlign: "center", marginTop: 40 }}>
            <IonSpinner name="crescent" />
          </div>
        ) : erreur ? (
          <div className="ion-padding">
            <IonNote color="danger">{erreur}</IonNote>
            <IonButton expand="block" fill="outline" onClick={() => void charger()}>
              Réessayer
            </IonButton>
          </div>
        ) : totalArrets === 0 && tournees.length === 0 ? (
          <div className="ion-padding ion-text-center">
            <IonText color="medium">
              <p>Aucune tournée pour aujourd'hui.</p>
            </IonText>
          </div>
        ) : (
          tournees.map((t) => {
            const demarree = t.statut !== "planifiee";
            return (
              <IonList inset key={t.tournee_id}>
                <IonListHeader>
                  <IonLabel>
                    <strong>Zone {t.zone}</strong> — {t.arrets.length} arrêt
                    {t.arrets.length > 1 ? "s" : ""}
                  </IonLabel>
                </IonListHeader>

                {!demarree ? (
                  <div className="ion-padding">
                    <IonNote style={{ display: "block", marginBottom: 8 }}>
                      Fais la prise de service pour démarrer.
                    </IonNote>
                    <IonButton expand="block" onClick={() => setPriseTournee(t)}>
                      Prendre le service
                    </IonButton>
                  </div>
                ) : t.arrets.length === 0 ? (
                  <IonItem>
                    <IonNote>Aucun arrêt planifié.</IonNote>
                  </IonItem>
                ) : (
                  <>
                    {t.arrets.map((a) => (
                      <ArretLigne
                        key={a.collecte_id}
                        arret={a}
                        statutLocal={statutLocal(a.collecte_id)}
                        onTap={() => setArretActif(a)}
                      />
                    ))}
                    <div className="ion-padding">
                      <IonButton
                        expand="block"
                        color="danger"
                        fill="outline"
                        onClick={() => setClotureTournee(t)}
                      >
                        Clôturer la tournée
                      </IonButton>
                    </div>
                  </>
                )}
              </IonList>
            );
          })
        )}

        <ArretModal arret={arretActif} onFermer={() => setArretActif(null)} />
        {priseTournee && (
          <PriseServiceModal
            tournee={priseTournee}
            ouvert
            onFermer={() => setPriseTournee(null)}
            onFait={() => {
              setPriseTournee(null);
              void charger();
            }}
          />
        )}
        {clotureTournee && (
          <ClotureModal
            tournee={clotureTournee}
            ouvert
            onFermer={() => setClotureTournee(null)}
            onFait={() => {
              setClotureTournee(null);
              void charger();
            }}
          />
        )}
      </IonContent>
    </IonPage>
  );
}
