/**
 * Illustration d'une bouteille de gaz domestique (bombonne GPL) en SVG.
 *
 * Dessin net et autoportant (aucune image externe), lisible en thème clair comme sombre :
 * corps cylindrique métallisé bleu, collerette de protection, robinet/volant, étiquette
 * avec une flamme. Utilisé en relief dans le bouton « Commander du gaz ».
 */
export function BouteilleGaz({ size = 44 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={(size * 72) / 56}
      viewBox="0 0 56 72"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label="Bouteille de gaz"
    >
      <defs>
        <linearGradient id="bgCorps" x1="14" y1="22" x2="42" y2="64" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#60a5fa" />
          <stop offset="0.55" stopColor="#2563eb" />
          <stop offset="1" stopColor="#1e40af" />
        </linearGradient>
        <linearGradient id="bgMetal" x1="20" y1="14" x2="36" y2="24" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#e2e8f0" />
          <stop offset="1" stopColor="#94a3b8" />
        </linearGradient>
      </defs>

      {/* socle */}
      <rect x="16" y="61" width="24" height="7" rx="2.5" fill="#1e3a8a" />
      {/* corps cylindrique */}
      <rect x="14" y="22" width="28" height="42" rx="12" fill="url(#bgCorps)" stroke="#1e3a8a" strokeWidth="1" />
      {/* reflet */}
      <rect x="18.5" y="27" width="4.5" height="30" rx="2.25" fill="#ffffff" opacity="0.38" />
      {/* étiquette + flamme */}
      <rect x="15.5" y="38" width="25" height="12" rx="2.5" fill="#f8fafc" opacity="0.96" />
      <path
        d="M28 40.3c2.6 1.9 2.9 4.2 1.3 6-0.5 0.6-1.4 0.6-1.9 0.1 1-1 0.4-2-0.2-2.4-0.2 1-0.9 1.4-1.6 1.9-0.6 0.4-0.9 1.3-0.4 2.1-1.6-0.6-2.2-2.7-1.1-4.3 0.9-1.3 2.4-1.7 2.4-3.4 0.6 0.2 1.1 0.6 1.5 0z"
        fill="#f97316"
      />
      {/* collerette de protection */}
      <path d="M20 22 L22.5 14 L33.5 14 L36 22 Z" fill="url(#bgMetal)" stroke="#64748b" strokeWidth="0.8" />
      {/* robinet */}
      <rect x="24" y="9" width="8" height="6" rx="1.5" fill="#64748b" />
      <rect x="27" y="5" width="2" height="5" rx="1" fill="#94a3b8" />
      <circle cx="28" cy="6.5" r="3.2" fill="#475569" stroke="#cbd5e1" strokeWidth="0.8" />
    </svg>
  );
}
