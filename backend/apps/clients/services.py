"""Services clients : enrôlement, QR, déménagement (scénario §3)."""

from __future__ import annotations

import secrets

from django.contrib.gis.geos import Point
from django.db import transaction

from apps.clients.models import Client, Domicile, QrCode, StatutCycleVie, StatutQr, Volume
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.zones.services import zone_pour_point

#: Précision GPS exigée à l'enrôlement (scénario §3) : sinon nouvelle tentative.
PRECISION_MAX_M = 15.0


def generer_qr() -> QrCode:
    """Crée un QR libre avec un jeton aléatoire de 128 bits (non devinable)."""
    return QrCode.objects.create(jeton=secrets.token_hex(16), statut=StatutQr.LIBRE)


def attribuer_qr(domicile: Domicile, *, qr: QrCode | None = None) -> QrCode:
    """Attribue un QR libre à un domicile (en génère un si aucun n'est fourni)."""
    qr = qr or QrCode.objects.filter(statut=StatutQr.LIBRE).first() or generer_qr()
    if qr.statut != StatutQr.LIBRE:
        raise ErreurConflit("Ce QR n'est pas libre.")
    qr.statut = StatutQr.ATTRIBUE
    qr.domicile = domicile
    qr.attribue_le = maintenant()
    qr.save(update_fields=["statut", "domicile", "attribue_le", "modifie_le"])
    return qr


def desactiver_qr(qr: QrCode) -> QrCode:
    """Désactive un QR (abîmé/perdu) : il sera refusé au scan."""
    qr.statut = StatutQr.DESACTIVE
    qr.save(update_fields=["statut", "modifie_le"])
    return qr


@transaction.atomic
def enroler_domicile(
    *,
    nom: str,
    telephone: str,
    position: Point,
    precision_gps: float,
    email: str = "",
    repere: str = "",
    nb_personnes: int = 1,
    volume: str = Volume.MOYEN,
    client: Client | None = None,
) -> Domicile:
    """Enrôle un domicile sur place (agent commercial). Statut initial : Prospect.

    - Refuse si la précision GPS dépasse 15 m (nouvelle tentative exigée).
    - Détermine la zone par point-dans-polygone (None si hors zone : à traiter plus tard).
    - Réutilise `client` si fourni, sinon en crée un.
    """
    if precision_gps is None or precision_gps > PRECISION_MAX_M:
        raise ErreurValidation(
            f"Précision GPS insuffisante ({precision_gps} m > {PRECISION_MAX_M} m)."
        )
    if volume not in Volume.values:
        raise ErreurValidation(f"Volume inconnu : {volume!r}")

    if client is None:
        client = Client(nom=nom, telephone=telephone, email=email)
        client.full_clean()
        client.save()

    zone = zone_pour_point(position)
    domicile = Domicile(
        client=client, position=position, precision_gps=precision_gps, zone=zone,
        repere=repere, nb_personnes=nb_personnes, volume=volume,
        statut=StatutCycleVie.PROSPECT,
    )
    domicile.full_clean(exclude=["zone"] if zone is None else None)
    domicile.save()
    return domicile


@transaction.atomic
def demenager(
    domicile: Domicile, *, nouvelle_position: Point, precision_gps: float, repere: str = ""
) -> Domicile:
    """Déménagement : clôt l'ancien domicile et en crée un nouveau (§2).

    L'historique (passages, GPS) reste rattaché à l'ancienne adresse.
    """
    if precision_gps is None or precision_gps > PRECISION_MAX_M:
        raise ErreurValidation(f"Précision GPS insuffisante ({precision_gps} m).")

    domicile.actif = False
    domicile.actif_jusquau = aujourdhui()
    domicile.save(update_fields=["actif", "actif_jusquau", "modifie_le"])

    return Domicile.objects.create(
        client=domicile.client,
        position=nouvelle_position,
        precision_gps=precision_gps,
        zone=zone_pour_point(nouvelle_position),
        repere=repere or domicile.repere,
        nb_personnes=domicile.nb_personnes,
        volume=domicile.volume,
        statut=StatutCycleVie.PROSPECT,
    )
