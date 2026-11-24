import { IonApp, IonRouterOutlet, IonSpinner } from "@ionic/react";
import { IonReactRouter } from "@ionic/react-router";
import { Redirect, Route } from "react-router-dom";

import { VersionGate } from "./components/VersionGate";
import { AjoutCollecteurPage } from "./pages/AjoutCollecteurPage";
import { AjoutTricyclePage } from "./pages/AjoutTricyclePage";
import { ConnexionPage } from "./pages/ConnexionPage";
import { EnrolementPage } from "./pages/EnrolementPage";
import { MaTourneePage } from "./pages/MaTourneePage";
import { AuthProvider, useAuth } from "./state/AuthContext";
import { SyncProvider } from "./state/SyncContext";

function Routes() {
  const { pret, connecte, claims } = useAuth();

  if (!pret) {
    return (
      <div style={{ display: "flex", height: "100%", alignItems: "center", justifyContent: "center" }}>
        <IonSpinner name="crescent" />
      </div>
    );
  }

  // L'agent commercial enrôle les domiciles ; les autres rôles suivent leur tournée.
  const accueil = claims?.role === "agent" ? "/enroler" : "/tournee";

  return (
    <IonReactRouter>
      <IonRouterOutlet>
        <Route exact path="/connexion">
          {connecte ? <Redirect to={accueil} /> : <ConnexionPage />}
        </Route>
        <Route exact path="/tournee">
          {connecte ? <MaTourneePage /> : <Redirect to="/connexion" />}
        </Route>
        <Route exact path="/enroler">
          {connecte ? <EnrolementPage /> : <Redirect to="/connexion" />}
        </Route>
        <Route exact path="/flotte">
          {connecte && claims?.role === "agent" ? <AjoutTricyclePage /> : <Redirect to={accueil} />}
        </Route>
        <Route exact path="/collecteurs">
          {connecte && claims?.role === "agent" ? <AjoutCollecteurPage /> : <Redirect to={accueil} />}
        </Route>
        <Route exact path="/">
          <Redirect to={connecte ? accueil : "/connexion"} />
        </Route>
      </IonRouterOutlet>
    </IonReactRouter>
  );
}

export function App() {
  return (
    <IonApp>
      <AuthProvider>
        <VersionGate>
          <SyncProvider>
            <Routes />
          </SyncProvider>
        </VersionGate>
      </AuthProvider>
    </IonApp>
  );
}
