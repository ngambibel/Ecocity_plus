import { ApiError, ErreurReseau, type ValiderPassageEntree } from "@ecocity/api-client";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { FileSynchro } from "./syncQueue";

// Stockage en mémoire partagé (comme Preferences, persiste entre instances).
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

async function viderStockage() {
  const mod = (await import("./storage")) as unknown as { __sac: Map<string, string> };
  mod.__sac.clear();
}

function payload(id: string): ValiderPassageEntree {
  return {
    jeton: `jeton-${id}`,
    identifiant: id,
    horodatage: "2026-10-31T08:00:00Z",
    lat: 4.05,
    lng: 9.7,
  };
}

async function enfilerPassage(file: FileSynchro, id: string) {
  return file.enfiler({
    id,
    type: "passage",
    collecte_id: `c-${id}`,
    libelle: `Client ${id}`,
    payload: payload(id),
  });
}

/** Client factice : seules `validerPassage`/`declarerIncident` sont utilisées. */
function client(validerPassage: (e: ValiderPassageEntree) => Promise<unknown>) {
  return { validerPassage } as unknown as import("@ecocity/api-client").EcoCityClient;
}

describe("FileSynchro", () => {
  beforeEach(viderStockage);

  it("vide la file quand l'envoi réussit", async () => {
    const file = new FileSynchro();
    await enfilerPassage(file, "op1");
    const envoi = vi.fn(async () => ({ passage_id: "p", statut: "collecte", distance_m: 1 }));

    const r = await file.synchroniser(client(envoi));

    expect(envoi).toHaveBeenCalledOnce();
    expect(r.envoyes).toBe(1);
    expect(r.restants).toBe(0);
    expect(file.nbEnAttente).toBe(0);
  });

  it("garde l'opération et signale hors ligne en cas de panne réseau", async () => {
    const file = new FileSynchro();
    await enfilerPassage(file, "op1");

    const r = await file.synchroniser(
      client(async () => {
        throw new ErreurReseau();
      }),
    );

    expect(r.horsLigne).toBe(true);
    expect(r.envoyes).toBe(0);
    expect(file.nbEnAttente).toBe(1);
    expect(file.liste()[0]!.tentatives).toBe(1);
  });

  it("passe en échec sur un rejet métier 4xx et continue la file", async () => {
    const file = new FileSynchro();
    await enfilerPassage(file, "op1");
    await enfilerPassage(file, "op2");

    const envoi = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(409, "conflit", "Hors du jour de tournée."))
      .mockResolvedValueOnce({ passage_id: "p2", statut: "collecte", distance_m: 1 });

    const r = await file.synchroniser(client(envoi));

    expect(envoi).toHaveBeenCalledTimes(2); // n'a pas bloqué sur op1
    expect(r.echecs).toBe(1);
    expect(r.envoyes).toBe(1);
    expect(file.nbEchecs).toBe(1);
    expect(file.nbEnAttente).toBe(0);
  });

  it("s'arrête à la première coupure réseau sans sauter d'opération", async () => {
    const file = new FileSynchro();
    await enfilerPassage(file, "op1");
    await enfilerPassage(file, "op2");

    const envoi = vi.fn(async () => {
      throw new ErreurReseau();
    });

    await file.synchroniser(client(envoi));

    expect(envoi).toHaveBeenCalledOnce(); // op2 pas touchée : ordre préservé
    expect(file.nbEnAttente).toBe(2);
  });

  it("persiste la file entre deux instances (survie à la fermeture)", async () => {
    const a = new FileSynchro();
    await enfilerPassage(a, "op1");

    const b = new FileSynchro();
    await b.charger();
    expect(b.nbEnAttente).toBe(1);
    expect(b.liste()[0]!.id).toBe("op1");
  });

  it("abandonne une opération en échec", async () => {
    const file = new FileSynchro();
    await enfilerPassage(file, "op1");
    await file.synchroniser(
      client(async () => {
        throw new ApiError(400, "validation", "QR désactivé.");
      }),
    );
    expect(file.nbEchecs).toBe(1);

    await file.abandonner("op1");
    expect(file.liste()).toHaveLength(0);
  });
});
