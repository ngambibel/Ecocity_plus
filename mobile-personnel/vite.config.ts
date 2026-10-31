/// <reference types="vitest/config" />
import path from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      // Monorepo : on consomme la source TS du client API (transpilée par Vite).
      "@ecocity/api-client": path.resolve(__dirname, "../packages/api-client/src/index.ts"),
    },
  },
  server: {
    // Autorise la lecture hors de la racine (le package est dans ../packages).
    fs: { allow: [".."] },
  },
  test: {
    globals: true,
    environment: "jsdom",
  },
});
