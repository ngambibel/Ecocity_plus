import { describe, expect, it } from "vitest";

import { composerE164, normaliserLocal, PAYS, PAYS_DEFAUT } from "./telephone";

describe("normaliserLocal", () => {
  it("ne garde que les chiffres", () => {
    expect(normaliserLocal("6 12-34.56 78")).toBe("612345678");
  });
  it("retire le 0 initial (notation locale)", () => {
    expect(normaliserLocal("0612345678")).toBe("612345678");
  });
  it("vide si aucun chiffre", () => {
    expect(normaliserLocal("abc")).toBe("");
  });
});

describe("composerE164", () => {
  it("compose +indicatif+numéro", () => {
    expect(composerE164("237", "6 12 34 56 78")).toBe("+237612345678");
  });
  it("renvoie vide si pas de numéro", () => {
    expect(composerE164("237", "")).toBe("");
  });
  it("Cameroun est le pays par défaut", () => {
    expect(PAYS_DEFAUT.iso).toBe("CM");
    expect(PAYS_DEFAUT.indicatif).toBe("237");
  });
  it("la liste contient plusieurs pays africains", () => {
    expect(PAYS.length).toBeGreaterThanOrEqual(10);
    expect(PAYS.map((p) => p.iso)).toContain("SN");
  });
});
