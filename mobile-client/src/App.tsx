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
import { homeOutline, personOutline, walletOutline } from "ionicons/icons";
import { Redirect, Route } from "react-router-dom";

import { VersionGate } from "./components/VersionGate";
import { AccueilPage } from "./pages/AccueilPage";
import { ConnexionPage } from "./pages/ConnexionPage";
import { HistoriquePage } from "./pages/HistoriquePage";
import { ProfilPage } from "./pages/ProfilPage";
import { AuthProvider, useAuth } from "./state/AuthContext";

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

function Routes() {
  const { pret, connecte } = useAuth();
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
        <AppConnectee />
      ) : (
        <IonRouterOutlet>
          <Route><ConnexionPage /></Route>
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
