import { describe, expect, it } from "vitest";

import { lireClaims } from "./jwt";

/** Encode un payload en segment base64url (sans signature valide : décodage seul). */
function fabriquerJeton(payload: Record<string, unknown>): string {
  const b64url = (o: unknown) =>
    btoa(JSON.stringify(o)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64url({ alg: "HS256", typ: "JWT" })}.${b64url(payload)}.signature`;
}

describe("lireClaims", () => {
  it("lit le rôle, le nom et les droits montant", () => {
    const jeton = fabriquerJeton({
      role: "collecteur",
      nom: "Paul",
      peut_voir_montants: false,
      exp: 1800000000,
    });
    const claims = lireClaims(jeton);
    expect(claims).toMatchObject({
      role: "collecteur",
      nom: "Paul",
      peut_voir_montants: false,
    });
  });

  it("renvoie null pour un jeton malformé", () => {
    expect(lireClaims("pas-un-jwt")).toBeNull();
    expect(lireClaims("a.b")).toBeNull();
  });
});
