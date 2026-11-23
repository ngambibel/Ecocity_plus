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
import { chevronForward, cloudOfflineOutline, logOutOutline, navigateOutline } from "ionicons/icons";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ArretModal } from "../components/ArretModal";
import { type ArretCarto, CarteTournee } from "../components/CarteTournee";
import { ClotureModal } from "../components/ClotureModal";
import { PriseServiceModal } from "../components/PriseServiceModal";
import { SyncBanner } from "../components/SyncBanner";
import { chargerTournee, type SourceTournee } from "../data/tournee";
import { type PositionAppareil, suivrePosition } from "../native/geo";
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

/** Pastille colorée + libellé pour la légende de la carte. */
function LegendePoint({ couleur, libelle }: { couleur: string; libelle: string }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
      <span
        style={{
          width: 12,
          height: 12,
          borderRadius: "50%",
          background: couleur,
          border: "2px solid #fff",
          boxShadow: "0 0 0 1px rgba(0,0,0,0.15)",
          flex: "0 0 auto",
        }}
      />
      {libelle}
    </span>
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

  const [position, setPosition] = useState<PositionAppareil | null>(null);
  const [messageCarte, setMessageCarte] = useState<string | null>(null);

  // Suivi GPS continu du collecteur tant que l'écran est affiché.
  // On garde le dernier point connu même si un relevé échoue (erreur transitoire).
  useEffect(() => {
    const arreter = suivrePosition((p) => setPosition(p));
    return arreter;
  }, []);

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

  // Arrêts de toutes les tournées, enrichis du statut local, pour la carte.
  const arretsCarto = useMemo<ArretCarto[]>(
    () =>
      tournees.flatMap((t) =>
        t.arrets.map((a) => {
          const op = operations.find((o) => o.collecte_id === a.collecte_id);
          const sl = op ? (op.statut === "echec" ? "echec" : "en_file") : null;
          return { arret: a, statutLocal: sl };
        }),
      ),
    [tournees, operations],
  );

  // Tournée d'appartenance de chaque arrêt (pour exiger la prise de service).
  const tourneeParArret = useMemo(() => {
    const m = new Map<string, Tournee>();
    tournees.forEach((t) => t.arrets.forEach((a) => m.set(a.collecte_id, t)));
    return m;
  }, [tournees]);

  // Tap sur un marqueur : ouvre l'action seulement si le service est pris.
  function selectionnerArret(a: Arret) {
    const t = tourneeParArret.get(a.collecte_id);
    if (t && t.statut === "planifiee") {
      setMessageCarte(`Prends d'abord le service (Zone ${t.zone}) pour collecter.`);
      return;
    }
    setMessageCarte(null);
    setArretActif(a);
  }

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
              Bonjour {claims?.nom || "collecteur"}
              {claims?.ville_nom ? ` · ${claims.ville_nom}` : ""} · {aujourdhuiIso()}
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

        {!chargement && !erreur && totalArrets > 0 && (
          <div className="ion-padding" style={{ paddingTop: 0 }}>
            <CarteTournee
              arrets={arretsCarto}
              position={position}
              onSelectArret={selectionnerArret}
            />
            <div
              style={{
                display: "flex",
                flexWrap: "wrap",
                gap: 12,
                marginTop: 8,
                fontSize: 13,
                opacity: 0.85,
              }}
            >
              <LegendePoint couleur="#eb445a" libelle="À collecter" />
              <LegendePoint couleur="#2dd36f" libelle="Collecté" />
              <LegendePoint couleur="#ff9f0a" libelle="En file" />
              <LegendePoint couleur="#3880ff" libelle="Ma position" />
            </div>
            {!position && (
              <IonNote
                color="medium"
                style={{ display: "flex", alignItems: "center", gap: 6, marginTop: 6 }}
              >
                <IonIcon icon={navigateOutline} />
                Position GPS en attente — active la localisation.
              </IonNote>
            )}
            {messageCarte && (
              <IonNote color="warning" style={{ display: "block", marginTop: 6 }}>
                {messageCarte}
              </IonNote>
            )}
          </div>
        )}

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
