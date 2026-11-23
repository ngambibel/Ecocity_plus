import { setupIonicReact } from "@ionic/react";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";

/* Styles de base Ionic (obligatoires). */
import "@ionic/react/css/core.css";
import "@ionic/react/css/normalize.css";
import "@ionic/react/css/structure.css";
import "@ionic/react/css/typography.css";
import "@ionic/react/css/padding.css";
import "@ionic/react/css/flex-utils.css";
import "@ionic/react/css/text-alignment.css";

/* Carte Leaflet (tuiles OpenStreetMap). */
import "leaflet/dist/leaflet.css";

/* Thème EcoCity. */
import "./theme/variables.css";
import "./theme/ecocity.css";

setupIonicReact({ mode: "md" });

const racine = document.getElementById("root");
if (!racine) throw new Error("Élément racine introuvable.");

createRoot(racine).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
