/**
 * Coquille d'un écran de l'app client, au design « Ember Grid » des maquettes :
 * en-tête collant (emblème + salutation + actions + avatar) et zone de contenu
 * centrée, rendus à l'intérieur d'<IonPage>/<IonContent> pour conserver le
 * comportement Ionic (scroll, pull-to-refresh, transitions, barre d'onglets).
 */
import {
  IonContent,
  IonPage,
  IonRefresher,
  IonRefresherContent,
  type RefresherCustomEvent,
} from "@ionic/react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "../state/AuthContext";

function initiales(nom?: string | null): string {
  const n = (nom || "").trim();
  if (!n) return "EC";
  const mots = n.split(/\s+/).filter(Boolean);
  const deux = mots.length >= 2 ? mots[0]![0]! + mots[1]![0]! : n.slice(0, 2);
  return deux.toUpperCase();
}

export function EcranClient({
  salutation,
  titre,
  action,
  onRefresh,
  narrow,
  children,
}: {
  /** Petite ligne au-dessus du titre (date, contexte). */
  salutation?: ReactNode;
  /** Titre de l'écran (ex. « Bonjour Aïcha »). */
  titre: ReactNode;
  /** Bouton d'action à droite de l'en-tête (facultatif). */
  action?: ReactNode;
  /** Rafraîchissement par tirer-pour-recharger (facultatif). */
  onRefresh?: () => Promise<void>;
  /** Contenu plus étroit (formulaires, reçus). */
  narrow?: boolean;
  children: ReactNode;
}) {
  const { claims } = useAuth();

  async function rafraichir(e: RefresherCustomEvent) {
    try {
      await onRefresh?.();
    } finally {
      await e.detail.complete();
    }
  }

  return (
    <IonPage>
      <IonContent className="eco-screen">
        {onRefresh && (
          <IonRefresher slot="fixed" onIonRefresh={rafraichir}>
            <IonRefresherContent />
          </IonRefresher>
        )}
        <div className="cbody">
          <header className="chead">
            <div className="logo">
              <img src="/emblem.png" alt="" />
              <b>EcoCity</b>
            </div>
            <div className="hello" style={{ marginRight: "auto" }}>
              {salutation && <small>{salutation}</small>}
              <h2 style={{ fontSize: 19 }}>{titre}</h2>
            </div>
            {action}
            <Link className="av" to="/profil" aria-label="Profil">
              {initiales(claims?.nom)}
            </Link>
          </header>
          <main className={narrow ? "cmain narrow" : "cmain"}>{children}</main>
        </div>
      </IonContent>
    </IonPage>
  );
}
