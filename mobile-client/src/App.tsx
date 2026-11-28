import {
  IonApp,
  IonIcon,
  IonLabel,
  IonRouterOutlet,
  IonSpinner,
  IonTabBar,
  IonTabButton,
  IonTabs,
} from "@ionic/react";
import { IonReactRouter } from "@ionic/react-router";
import { cubeOutline, homeOutline, mapOutline, personOutline, walletOutline } from "ionicons/icons";
import { useState } from "react";
import { Redirect, Route } from "react-router-dom";

import { VersionGate } from "./components/VersionGate";
import { AccueilPage } from "./pages/AccueilPage";
import { ConnexionPage } from "./pages/ConnexionPage";
import { DepotsPage } from "./pages/DepotsPage";
import { HistoriquePage } from "./pages/HistoriquePage";
import { InscriptionPage } from "./pages/InscriptionPage";
import { LivreurPage } from "./pages/LivreurPage";
import { ProfilLivreurPage } from "./pages/ProfilLivreurPage";
import { ProfilPage } from "./pages/ProfilPage";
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

function AppConnectee() {
  return (
    <IonTabs>
      <IonRouterOutlet>
        <Route exact path="/accueil"><AccueilPage /></Route>
        <Route exact path="/historique"><HistoriquePage /></Route>
        <Route exact path="/profil"><ProfilPage /></Route>
        <Route exact path="/"><Redirect to="/accueil" /></Route>
      </IonRouterOutlet>
      <IonTabBar slot="bottom">
        <IonTabButton tab="accueil" href="/accueil">
          <IonIcon icon={homeOutline} /><IonLabel>Accueil</IonLabel>
        </IonTabButton>
        <IonTabButton tab="historique" href="/historique">
          <IonIcon icon={walletOutline} /><IonLabel>Paiements</IonLabel>
        </IonTabButton>
        <IonTabButton tab="profil" href="/profil">
          <IonIcon icon={personOutline} /><IonLabel>Profil</IonLabel>
        </IonTabButton>
      </IonTabBar>
    </IonTabs>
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
