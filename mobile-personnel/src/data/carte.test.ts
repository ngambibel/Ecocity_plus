import type { Arret } from "@ecocity/api-client";
import { describe, expect, it } from "vitest";

import { arretCliquable, couleurArret } from "./carte";

function arret(statut: Arret["statut"]): Arret {
  return {
    collecte_id: "c1",
    ordre: 1,
    statut,
    date_effective: "2026-11-14",
    client: "Client",
    repere: "repère",
    volume: "moyen",
    lat: 4.06,
    lng: 9.73,
  };
}

describe("couleurArret", () => {
  it("rouge pour un arrêt à collecter", () => {
    expect(couleurArret("planifiee", null)).toBe("#eb445a");
  });

  it("vert pour un arrêt collecté", () => {
    expect(couleurArret("effectuee", null)).toBe("#2dd36f");
  });

  it("orange quand la collecte est en file de synchro, même si planifiée", () => {
    expect(couleurArret("planifiee", "en_file")).toBe("#ff9f0a");
  });

  it("le statut local prime sur le statut serveur", () => {
    expect(couleurArret("effectuee", "en_file")).toBe("#ff9f0a");
  });
});

describe("arretCliquable", () => {
  it("cliquable si planifié et non en file", () => {
    expect(arretCliquable({ arret: arret("planifiee"), statutLocal: null })).toBe(true);
  });

  it("non cliquable si déjà en file", () => {
    expect(arretCliquable({ arret: arret("planifiee"), statutLocal: "en_file" })).toBe(false);
  });

  it("non cliquable si déjà collecté", () => {
    expect(arretCliquable({ arret: arret("effectuee"), statutLocal: null })).toBe(false);
  });
});
