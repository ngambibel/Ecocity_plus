/// <reference types="vitest/config" />
import path from "node:path";

import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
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
