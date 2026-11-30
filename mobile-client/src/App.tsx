import {
  IonApp,
  IonIcon,
  IonLabel,
  IonRouterOutlet,
  IonSpinner,
  IonTabBar,
  IonTabButton,
  IonTabs,
  useIonRouter,
} from "@ionic/react";
import { IonReactRouter } from "@ionic/react-router";
import { cubeOutline, mapOutline, personOutline } from "ionicons/icons";
import { useState } from "react";
import { Redirect, Route, useLocation } from "react-router-dom";

import { VersionGate } from "./components/VersionGate";
import { AccueilPage } from "./pages/AccueilPage";
import { ConnexionPage } from "./pages/ConnexionPage";
import { DepotsPage } from "./pages/DepotsPage";
import { HistoriquePage } from "./pages/HistoriquePage";
import { InscriptionPage } from "./pages/InscriptionPage";
import { LivreurPage } from "./pages/LivreurPage";
import { ProfilLivreurPage } from "./pages/ProfilLivreurPage";
import { ProfilPage } from "./pages/ProfilPage";
import { ProgrammePage } from "./pages/ProgrammePage";
import { ScannerPage } from "./pages/ScannerPage";
import { AuthProvider, useAuth } from "./state/AuthContext";

/** Écran d'entrée (déconnecté) : bascule entre connexion et inscription. */
function Accueil() {
  const [vue, setVue] = useState<"connexion" | "inscription">("connexion");
  return vue === "connexion" ? (
    <ConnexionPage onInscription={() => setVue("inscription")} />
  ) : (
    <InscriptionPage onConnexion={() => setVue("connexion")} />
  );
}

/** Barre d'onglets flottante du client (design « Ember Grid »).
 * Navigation en direction « root » (via useIonRouter) : pas d'empilement de pages. */
function BarreOnglets() {
  const router = useIonRouter();
  const { pathname } = useLocation();
  const aller = (to: string) => () => router.push(to, "root", "replace");
  const actif = (prefixe: string) => (pathname.startsWith(prefixe) ? "tab on" : "tab");
  return (
    <nav className="ecotab" aria-label="Navigation principale">
      <button type="button" className={actif("/accueil")} onClick={aller("/accueil")} aria-label="Accueil">
        <i className="ic i-home" />
        <b>Accueil</b>
      </button>
      <button type="button" className={actif("/programme")} onClick={aller("/programme")} aria-label="Programme">
        <i className="ic i-cal" />
        <b>Programme</b>
      </button>
      <button type="button" className="fab" onClick={aller("/scanner")} aria-label="Scanner le QR">
        <i className="ic i-qr" />
      </button>
      <button type="button" className={actif("/historique")} onClick={aller("/historique")} aria-label="Paiements">
        <i className="ic i-wallet" />
        <b>Paiements</b>
      </button>
      <button type="button" className={actif("/profil")} onClick={aller("/profil")} aria-label="Profil">
        <i className="ic i-user" />
        <b>Profil</b>
      </button>
    </nav>
  );
}

function AppConnectee() {
  return (
    <>
      <IonRouterOutlet>
        <Route exact path="/accueil"><AccueilPage /></Route>
        <Route exact path="/programme"><ProgrammePage /></Route>
        <Route exact path="/scanner"><ScannerPage /></Route>
        <Route exact path="/historique"><HistoriquePage /></Route>
        <Route exact path="/profil"><ProfilPage /></Route>
        <Route exact path="/"><Redirect to="/accueil" /></Route>
      </IonRouterOutlet>
      <BarreOnglets />
    </>
  );
}

/** Interface du livreur de gaz (même PWA, écrans dédiés au rôle livreur). */
function AppLivreur() {
  return (
    <IonTabs>
      <IonRouterOutlet>
        <Route exact path="/livraisons"><LivreurPage /></Route>
        <Route exact path="/depots"><DepotsPage /></Route>
        <Route exact path="/profil"><ProfilLivreurPage /></Route>
        <Route exact path="/"><Redirect to="/livraisons" /></Route>
      </IonRouterOutlet>
      <IonTabBar slot="bottom">
        <IonTabButton tab="livraisons" href="/livraisons">
          <IonIcon icon={cubeOutline} /><IonLabel>Livraisons</IonLabel>
        </IonTabButton>
        <IonTabButton tab="depots" href="/depots">
          <IonIcon icon={mapOutline} /><IonLabel>Dépôts</IonLabel>
        </IonTabButton>
        <IonTabButton tab="profil" href="/profil">
          <IonIcon icon={personOutline} /><IonLabel>Profil</IonLabel>
        </IonTabButton>
      </IonTabBar>
    </IonTabs>
  );
}

function Routes() {
  const { pret, connecte, claims } = useAuth();
  if (!pret) {
    return (
      <div style={{ display: "flex", height: "100%", alignItems: "center", justifyContent: "center" }}>
        <IonSpinner name="crescent" />
      </div>
    );
  }
  return (
    <IonReactRouter>
      {connecte ? (
        claims?.role === "livreur" ? <AppLivreur /> : <AppConnectee />
      ) : (
        <IonRouterOutlet>
          <Route><Accueil /></Route>
        </IonRouterOutlet>
      )}
    </IonReactRouter>
  );
}

export function App() {
  return (
    <IonApp>
      <AuthProvider>
        <VersionGate>
          <Routes />
        </VersionGate>
      </AuthProvider>
    </IonApp>
  );
}
