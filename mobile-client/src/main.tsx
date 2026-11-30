import { Capacitor } from "@capacitor/core";
import { setupIonicReact } from "@ionic/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { registerSW } from "virtual:pwa-register";

import { App } from "./App";

import "@ionic/react/css/core.css";
import "@ionic/react/css/normalize.css";
import "@ionic/react/css/structure.css";
import "@ionic/react/css/typography.css";
import "@ionic/react/css/padding.css";
import "@ionic/react/css/flex-utils.css";
import "@ionic/react/css/text-alignment.css";

import "leaflet/dist/leaflet.css";

import "./theme/variables.css";
import "./theme/ecocity.css";
// Design system « Ember Grid » (maquettes app client) : polices, jetons + composants, coquille.
import "./theme/ds-fonts.css";
import "./theme/ds-core.css";
import "./theme/ds-client.css";
import "./theme/ds-app.css";

setupIonicReact({ mode: "md" });

// Service worker de la PWA (installation + hors ligne) — sur le web seulement ;
// sur mobile natif, Capacitor sert les fichiers localement et n'en a pas besoin.
// `autoUpdate` : la nouvelle version s'applique au prochain lancement.
if (!Capacitor.isNativePlatform()) {
  registerSW({ immediate: true });
}

const racine = document.getElementById("root");
if (!racine) throw new Error("Élément racine introuvable.");

createRoot(racine).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
