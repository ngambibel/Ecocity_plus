/** Pays africains proposés (indicatif + drapeau). Cameroun par défaut. */
export interface Pays {
  iso: string;
  nom: string;
  indicatif: string; // sans le « + »
  drapeau: string;
}

const CAMEROUN: Pays = { iso: "CM", nom: "Cameroun", indicatif: "237", drapeau: "🇨🇲" };

export const PAYS: Pays[] = [
  CAMEROUN,
  { iso: "CI", nom: "Côte d'Ivoire", indicatif: "225", drapeau: "🇨🇮" },
  { iso: "SN", nom: "Sénégal", indicatif: "221", drapeau: "🇸🇳" },
  { iso: "GA", nom: "Gabon", indicatif: "241", drapeau: "🇬🇦" },
  { iso: "CG", nom: "Congo", indicatif: "242", drapeau: "🇨🇬" },
  { iso: "CD", nom: "RD Congo", indicatif: "243", drapeau: "🇨🇩" },
  { iso: "TD", nom: "Tchad", indicatif: "235", drapeau: "🇹🇩" },
  { iso: "CF", nom: "Centrafrique", indicatif: "236", drapeau: "🇨🇫" },
  { iso: "BJ", nom: "Bénin", indicatif: "229", drapeau: "🇧🇯" },
  { iso: "TG", nom: "Togo", indicatif: "228", drapeau: "🇹🇬" },
  { iso: "BF", nom: "Burkina Faso", indicatif: "226", drapeau: "🇧🇫" },
  { iso: "ML", nom: "Mali", indicatif: "223", drapeau: "🇲🇱" },
  { iso: "NE", nom: "Niger", indicatif: "227", drapeau: "🇳🇪" },
  { iso: "GN", nom: "Guinée", indicatif: "224", drapeau: "🇬🇳" },
  { iso: "NG", nom: "Nigéria", indicatif: "234", drapeau: "🇳🇬" },
  { iso: "GH", nom: "Ghana", indicatif: "233", drapeau: "🇬🇭" },
];

export const PAYS_DEFAUT: Pays = CAMEROUN;

/** Garde uniquement les chiffres et retire les 0 initiaux (notation locale). */
export function normaliserLocal(saisie: string): string {
  return saisie.replace(/\D/g, "").replace(/^0+/, "");
}

/** Compose l'E.164 (`+<indicatif><numéro>`), ou "" si pas de numéro. */
export function composerE164(indicatif: string, local: string): string {
  const n = normaliserLocal(local);
  return n ? `+${indicatif}${n}` : "";
}

/** Décompose un E.164 en pays + numéro local (pour préremplir un champ téléphone).
 * Essaie les indicatifs connus du plus long au plus court ; repli sur le pays par défaut. */
export function decomposerE164(e164: string | null | undefined): { iso: string; local: string } {
  const sansPlus = (e164 || "").replace(/[^\d]/g, "");
  const pays = [...PAYS]
    .sort((a, b) => b.indicatif.length - a.indicatif.length)
    .find((p) => sansPlus.startsWith(p.indicatif));
  if (pays) return { iso: pays.iso, local: sansPlus.slice(pays.indicatif.length) };
  return { iso: PAYS_DEFAUT.iso, local: sansPlus };
}
