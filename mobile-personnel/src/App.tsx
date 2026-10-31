import { IonApp, IonRouterOutlet, IonSpinner } from "@ionic/react";
import { IonReactRouter } from "@ionic/react-router";
import { Redirect, Route } from "react-router-dom";

import { ConnexionPage } from "./pages/ConnexionPage";
import { MaTourneePage } from "./pages/MaTourneePage";
import { AuthProvider, useAuth } from "./state/AuthContext";
import { SyncProvider } from "./state/SyncContext";

function Routes() {
  const { pret, connecte } = useAuth();

  // Tant que les jetons ne sont pas restaurés, on n'affiche pas de route (évite un
  // aller-retour Connexion → Tournée au démarrage).
  if (!pret) {
    return (
      <div
        style={{
          display: "flex",
          height: "100%",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <IonSpinner name="crescent" />
      </div>
    );
  }

  return (
    <IonReactRouter>
      <IonRouterOutlet>
        <Route exact path="/connexion">
          {connecte ? <Redirect to="/tournee" /> : <ConnexionPage />}
        </Route>
        <Route exact path="/tournee">
          {connecte ? <MaTourneePage /> : <Redirect to="/connexion" />}
        </Route>
        <Route exact path="/">
          <Redirect to={connecte ? "/tournee" : "/connexion"} />
        </Route>
      </IonRouterOutlet>
    </IonReactRouter>
  );
}

export function App() {
  return (
    <IonApp>
      <AuthProvider>
        <SyncProvider>
          <Routes />
        </SyncProvider>
      </AuthProvider>
    </IonApp>
  );
}
