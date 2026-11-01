import { describe, expect, it } from "vitest";

import { lireClaims } from "./jwt";

function fabriquerJeton(payload: Record<string, unknown>): string {
  const b64url = (o: unknown) =>
    btoa(JSON.stringify(o)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  return `${b64url({ alg: "HS256", typ: "JWT" })}.${b64url(payload)}.sig`;
}

describe("lireClaims", () => {
  it("lit le rôle et le nom du client", () => {
    const jeton = fabriquerJeton({ role: "client", nom: "Awa" });
    expect(lireClaims(jeton)).toMatchObject({ role: "client", nom: "Awa" });
  });

  it("renvoie null pour un jeton malformé", () => {
    expect(lireClaims("x.y")).toBeNull();
  });
});
