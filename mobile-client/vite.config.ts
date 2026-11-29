/// <reference types="vitest/config" />
import path from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      // Le push d'arrière-plan est géré par un second worker Firebase (généré au build) ;
      // on ne le précache pas et il n'intervient pas dans le routage ci-dessous.
      includeAssets: ["favicon.svg", "apple-touch-icon-180.png", "fonts/*.woff2"],
      manifest: {
        name: "EcoCity",
        short_name: "EcoCity",
        description: "Collecte des déchets : renouvellement, programme, QR et paiements.",
        lang: "fr",
        dir: "ltr",
        start_url: "/",
        scope: "/",
        display: "standalone",
        orientation: "portrait",
        background_color: "#0B090C",
        theme_color: "#0B090C",
        categories: ["utilities", "lifestyle"],
        icons: [
          { src: "/pwa-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
          { src: "/pwa-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
          { src: "/pwa-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,png,svg,ico,woff2}"],
        // Ne jamais précacher le worker Firebase (cycle de vie propre).
        globIgnores: ["**/firebase-messaging-sw.js"],
        // Relais local des rappels de réabonnement (periodicsync + message), importé dans le SW.
        importScripts: ["/rappels-sw.js"],
        // Repli SPA pour les routes client, MAIS jamais pour le back-office / l'API / les tuiles.
        navigateFallback: "/index.html",
        navigateFallbackDenylist: [
          /^\/gestion\//,
          /^\/admin\//,
          /^\/api\//,
          /^\/tiles\//,
          /^\/static\//,
          /^\/connexion\//,
          /^\/deconnexion\//,
        ],
        runtimeCaching: [
          {
            // Données client lues : dernières valeurs disponibles hors ligne.
            urlPattern: ({ url, request }) =>
              request.method === "GET" && url.pathname.startsWith("/api/v1/moi/"),
            handler: "NetworkFirst",
            options: {
              cacheName: "ecocity-api",
              networkTimeoutSeconds: 4,
              expiration: { maxEntries: 100, maxAgeSeconds: 60 * 60 * 24 * 7 },
              cacheableResponse: { statuses: [0, 200] },
            },
          },
          {
            // Fond de carte : hors ligne, les tuiles déjà vues restent affichées.
            urlPattern: ({ url }) => url.pathname.startsWith("/tiles/"),
            handler: "CacheFirst",
            options: {
              cacheName: "ecocity-tuiles",
              expiration: { maxEntries: 600, maxAgeSeconds: 60 * 60 * 24 * 30 },
              cacheableResponse: { statuses: [0, 200] },
            },
          },
        ],
      },
      devOptions: { enabled: false },
    }),
  ],
  resolve: {
    alias: {
      "@ecocity/api-client": path.resolve(__dirname, "../packages/api-client/src/index.ts"),
    },
  },
  server: {
    fs: { allow: [".."] },
  },
  test: {
    globals: true,
    environment: "jsdom",
  },
});
