/**
 * Génère les icônes PWA dans `public/` à partir de l'icône de marque (`resources/icon.png`).
 * Exécuté une fois (hors build) ; les PNG produits sont versionnés.
 *
 *   docker run --rm -v /opt/ecocity/app:/app -w /app/mobile-client node:20-bookworm \
 *     bash -lc "npm i sharp@0.33 --no-save && node scripts/gen-icons.mjs"
 */
import { mkdirSync } from "node:fs";

import sharp from "sharp";

const SRC = "resources/icon.png";
const FOND = { r: 11, g: 9, b: 12, alpha: 1 }; // #0B090C

mkdirSync("public", { recursive: true });

async function main() {
  await sharp(SRC).resize(192, 192, { fit: "cover" }).png().toFile("public/pwa-192.png");
  await sharp(SRC).resize(512, 512, { fit: "cover" }).png().toFile("public/pwa-512.png");
  await sharp(SRC).resize(180, 180, { fit: "cover" }).png().toFile("public/apple-touch-icon-180.png");

  // Icône « maskable » : marque à 80 % centrée sur le fond, pour la zone de sécurité Android.
  const interieur = await sharp(SRC)
    .resize(410, 410, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } })
    .png()
    .toBuffer();
  await sharp({ create: { width: 512, height: 512, channels: 4, background: FOND } })
    .composite([{ input: interieur, gravity: "center" }])
    .png()
    .toFile("public/pwa-maskable-512.png");

  console.log("[gen-icons] icônes PWA générées dans public/.");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
