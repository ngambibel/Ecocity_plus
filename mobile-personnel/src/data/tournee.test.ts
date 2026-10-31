import { ErreurReseau, type Tournee } from "@ecocity/api-client";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { chargerTournee } from "./tournee";

// Cache en mémoire à la place de Capacitor Preferences (localStorage en jsdom suffit,
// mais on isole le test du stockage réel).
vi.mock("./storage", () => {
  const sac = new Map<string, string>();
  return {
    lireJson: async <T>(cle: string, defaut: T): Promise<T> => {
      const v = sac.get(cle);
      return v ? (JSON.parse(v) as T) : defaut;
    },
    ecrireJson: async (cle: string, valeur: unknown) => {
      sac.set(cle, JSON.stringify(valeur));
    },
    __sac: sac,
  };
});

const DATE = "2026-10-31";

function fausseTournee(): Tournee {
  return {
    tournee_id: "t1",
    zone: "Z1",
    date: DATE,
    statut: "planifiee",
    arrets: [],
  };
}

/** Faux client n'exposant que `maTournee`. */
function client(maTournee: (date?: string) => Promise<Tournee[]>) {
  return { maTournee } as unknown as import("@ecocity/api-client").EcoCityClient;
}

describe("chargerTournee", () => {
  beforeEach(async () => {
    const mod = (await import("./storage")) as unknown as { __sac: Map<string, string> };
    mod.__sac.clear();
  });

  it("charge le réseau et met en cache", async () => {
    const r = await chargerTournee(
      client(async () => [fausseTournee()]),
      DATE,
    );
    expect(r.source).toBe("reseau");
    expect(r.horsLigne).toBe(false);
    expect(r.tournees).toHaveLength(1);
  });

  it("ressert le cache en cas de panne réseau", async () => {
    // 1) remplir le cache via un chargement réseau réussi
    await chargerTournee(client(async () => [fausseTournee()]), DATE);
    // 2) réseau en panne → on doit retrouver la tournée en cache
    const r = await chargerTournee(
      client(async () => {
        throw new ErreurReseau();
      }),
      DATE,
    );
    expect(r.source).toBe("cache");
    expect(r.horsLigne).toBe(true);
    expect(r.tournees).toHaveLength(1);
  });

  it("propage une erreur non réseau (ex. auth)", async () => {
    await expect(
      chargerTournee(
        client(async () => {
          throw new Error("401");
        }),
        DATE,
      ),
    ).rejects.toThrow();
  });
});
