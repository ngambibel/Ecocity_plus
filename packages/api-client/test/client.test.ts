import { describe, expect, it, vi } from "vitest";

import { ApiError, EcoCityClient, ErreurReseau, nouvelIdentifiant } from "../src/index";

/** Fabrique une Response JSON. */
function json(corps: unknown, status = 200): Response {
  return new Response(JSON.stringify(corps), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function client(fetchImpl: typeof fetch, jetons?: { access: string; refresh: string }) {
  return new EcoCityClient({ baseUrl: "https://api.test", fetchImpl, jetons });
}

/** Mock de `fetch` dont les appels sont typés (args = Parameters<typeof fetch>). */
function mockFetch(impl: (...a: Parameters<typeof fetch>) => Promise<Response>) {
  return vi.fn(impl);
}

describe("EcoCityClient — authentification", () => {
  it("obtient les jetons et les mémorise", async () => {
    const fetchImpl = mockFetch(async () => json({ access: "a1", refresh: "r1" }));
    const onJetons = vi.fn();
    const c = new EcoCityClient({ baseUrl: "https://api.test", fetchImpl, onJetons });

    const j = await c.obtenirJetons("+237600000002", "secret");

    expect(j).toEqual({ access: "a1", refresh: "r1" });
    expect(c.estConnecte).toBe(true);
    expect(onJetons).toHaveBeenCalledWith({ access: "a1", refresh: "r1" });
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/auth/token/");
    expect(JSON.parse(init!.body as string)).toEqual({
      telephone: "+237600000002",
      password: "secret",
    });
    // La requête de connexion ne porte pas d'en-tête Authorization.
    expect((init!.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it("joint le jeton Bearer aux requêtes authentifiées", async () => {
    const fetchImpl = mockFetch(async () => json([]));
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    await c.maTournee();

    const [, init] = fetchImpl.mock.calls[0]!;
    expect((init!.headers as Record<string, string>).Authorization).toBe("Bearer a1");
  });
});

describe("EcoCityClient — restauration des jetons", () => {
  it("réinjecte des jetons persistés sans redéclencher onJetons", async () => {
    const fetchImpl = mockFetch(async () => json([]));
    const onJetons = vi.fn();
    const c = new EcoCityClient({ baseUrl: "https://api.test", fetchImpl, onJetons });

    c.restaurer({ access: "a1", refresh: "r1" });

    expect(c.estConnecte).toBe(true);
    expect(onJetons).not.toHaveBeenCalled(); // restauration ≠ changement d'état
    await c.maTournee();
    const [, init] = fetchImpl.mock.calls[0]!;
    expect((init!.headers as Record<string, string>).Authorization).toBe("Bearer a1");
  });
});

describe("EcoCityClient — rafraîchissement sur 401", () => {
  it("rafraîchit une fois puis rejoue la requête", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(json({ code: "token_not_valid" }, 401)) // ma-tournee
      .mockResolvedValueOnce(json({ access: "a2" }, 200)) // refresh
      .mockResolvedValueOnce(json([{ tournee_id: "t1" }], 200)); // rejeu
    const onJetons = vi.fn();
    const c = new EcoCityClient({
      baseUrl: "https://api.test",
      fetchImpl,
      jetons: { access: "a1", refresh: "r1" },
      onJetons,
    });

    const tournees = await c.maTournee();

    expect(tournees).toEqual([{ tournee_id: "t1" }]);
    expect(fetchImpl).toHaveBeenCalledTimes(3);
    expect(onJetons).toHaveBeenCalledWith({ access: "a2", refresh: "r1" });
    // Le rejeu porte le nouveau jeton.
    const [, dernier] = fetchImpl.mock.calls[2]!;
    expect((dernier!.headers as Record<string, string>).Authorization).toBe("Bearer a2");
  });

  it("déconnecte si le refresh est définitivement invalide", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValueOnce(json({ code: "token_not_valid" }, 401))
      .mockResolvedValueOnce(json({ code: "token_not_valid" }, 401)); // refresh refusé
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    await expect(c.maTournee()).rejects.toBeInstanceOf(ApiError);
    expect(c.estConnecte).toBe(false);
  });
});

describe("EcoCityClient — erreurs", () => {
  it("traduit {code, message} en ApiError avec le statut", async () => {
    const fetchImpl = vi.fn(async () =>
      json({ code: "conflit", message: "Hors du jour de tournée." }, 409),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    await expect(c.maTournee()).rejects.toMatchObject({
      code: "conflit",
      statut: 409,
      message: "Hors du jour de tournée.",
    });
  });

  it("transforme une panne réseau en ErreurReseau rejouable", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("Failed to fetch");
    });
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    await expect(c.maTournee()).rejects.toBeInstanceOf(ErreurReseau);
  });

  it("marque les erreurs 4xx comme définitives, pas les 5xx", () => {
    expect(new ApiError(409, "conflit", "x").estDefinitive).toBe(true);
    expect(new ApiError(500, "x", "x").estDefinitive).toBe(false);
    expect(new ApiError(401, "x", "x").estAuth).toBe(true);
  });
});

describe("EcoCityClient — passage idempotent", () => {
  it("envoie l'identifiant comme en-tête Idempotency-Key", async () => {
    const fetchImpl = mockFetch(async () =>
      json({ passage_id: "p1", statut: "collecte", distance_m: 12.3 }, 201),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    const r = await c.validerPassage({
      jeton: "abc",
      identifiant: "op-1",
      horodatage: "2026-10-31T08:00:00Z",
      lat: 4.05,
      lng: 9.7,
    });

    expect(r.statut).toBe("collecte");
    const [, init] = fetchImpl.mock.calls[0]!;
    expect((init!.headers as Record<string, string>)["Idempotency-Key"]).toBe("op-1");
  });
});

describe("EcoCityClient — compte client", () => {
  it("renouvelle via /moi/renouveler/ avec le bon corps", async () => {
    const fetchImpl = mockFetch(async () =>
      json({ reference: "PAY-X", statut: "en_attente", montant: 9000, lien: "" }, 201),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    const r = await c.renouveler({ domicile_id: "d1", duree_mois: 3, operateur: "mtn" });

    expect(r.reference).toBe("PAY-X");
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/moi/renouveler/");
    expect(JSON.parse(init!.body as string)).toEqual({
      domicile_id: "d1",
      duree_mois: 3,
      operateur: "mtn",
    });
  });

  it("enrôle un domicile via /agent/enroler/", async () => {
    const fetchImpl = mockFetch(async () =>
      json({ domicile_id: "d1", client: "Awa", zone: "Z1", hors_zone: false, qr_jeton: "abc", statut: "prospect" }, 201),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });
    const r = await c.enrolerDomicile({ nom: "Awa", telephone: "+237655000111", lat: 4.05, lng: 9.7, precision: 5 });
    expect(r.qr_jeton).toBe("abc");
    const [url] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/agent/enroler/");
  });

  it("signale une absence via /moi/absences/ avec le bon corps", async () => {
    const fetchImpl = mockFetch(async () => json({ id: "ab1", statut: "signalee" }, 201));
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    const r = await c.signalerAbsence({ domicile_id: "d1", debut: "2026-02-02", fin: "2026-02-09", motif: "Voyage" });

    expect(r.statut).toBe("signalee");
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/moi/absences/");
    expect(JSON.parse(init!.body as string)).toEqual({
      domicile_id: "d1",
      debut: "2026-02-02",
      fin: "2026-02-09",
      motif: "Voyage",
    });
  });

  it("liste mes absences via /moi/absences/", async () => {
    const fetchImpl = mockFetch(async () =>
      json([{ id: "ab1", domicile: "R", debut: "2026-02-02", fin: "2026-02-09", motif: "", confirmee: false }]),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });
    const l = await c.mesAbsences();
    expect(l[0]!.confirmee).toBe(false);
    const [url] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/moi/absences/");
  });

  it("interroge le version-gating sans jeton", async () => {
    const fetchImpl = mockFetch(async () =>
      json({ obligatoire: true, recommandee: false, a_jour: false, url_maj: "https://play", message: "maj" }),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });

    const g = await c.verifierVersion({ app: "ecocity-client", plateforme: "android", version: "1.0.0" });

    expect(g.obligatoire).toBe(true);
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/app/version/?app=ecocity-client&plateforme=android&version=1.0.0");
    expect((init!.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it("résout un QR scanné", async () => {
    const fetchImpl = mockFetch(async () =>
      json({ domicile_id: "d1", repere: "R", zone: "Z1", statut: "actif", montants: { "1": 3000 } }),
    );
    const c = client(fetchImpl, { access: "a1", refresh: "r1" });
    const d = await c.resoudreQr("jeton-abc");
    expect(d.domicile_id).toBe("d1");
    expect(d.montants["1"]).toBe(3000);
    const [url] = fetchImpl.mock.calls[0]!;
    expect(url).toBe("https://api.test/api/v1/moi/qr/resoudre/");
  });
});

describe("nouvelIdentifiant", () => {
  it("génère des identifiants uniques au format UUID", () => {
    const a = nouvelIdentifiant();
    const b = nouvelIdentifiant();
    expect(a).not.toBe(b);
    expect(a).toMatch(/^[0-9a-f-]{36}$/i);
  });
});
