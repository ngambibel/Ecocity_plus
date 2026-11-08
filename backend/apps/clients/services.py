"""Services clients : enrôlement, QR, déménagement (scénario §3)."""

from __future__ import annotations

import secrets

from django.contrib.gis.geos import Point
from django.db import transaction

from apps.clients.models import Absence, Client, Domicile, QrCode, StatutCycleVie, StatutQr, Volume
from apps.core.dates import aujourdhui, maintenant
from apps.core.exceptions import ErreurConflit, ErreurIntrouvable, ErreurValidation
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


# --- Côté compte client (app Client, Étape 7) --------------------------------
def domiciles_du_compte(utilisateur):
    """Domiciles rattachés au compte client. Le lien compte↔client est le **téléphone**
    Mobile Money (il n'y a pas de FK) : un compte voit les domiciles des clients qui
    portent son numéro."""
    return (
        Domicile.objects.filter(client__telephone=utilisateur.telephone)
        .select_related("client", "zone")
        .order_by("repere")
    )


def resoudre_qr_pour_compte(jeton: str, utilisateur) -> Domicile:
    """Résout un QR scanné vers le domicile du compte, pour un renouvellement.

    **Anti-énumération** (§7.6) : réponse identique (`ErreurIntrouvable`) que le QR soit
    inconnu, libre, désactivé, ou attribué au domicile **d'un autre client** — on ne révèle
    jamais l'existence d'un QR d'autrui.
    """
    qr = (
        QrCode.objects.filter(jeton=jeton)
        .select_related("domicile__client", "domicile__zone")
        .first()
    )
    if (
        qr is None
        or qr.statut != StatutQr.ATTRIBUE
        or qr.domicile is None
        or qr.domicile.client.telephone != utilisateur.telephone
    ):
        raise ErreurIntrouvable("QR inconnu.")
    return qr.domicile


# --- Inscription publique d'un prospect (site public, Étape 9) ----------------
def inscrire_prospect(
    *,
    nom: str,
    telephone: str,
    position: Point,
    email: str = "",
    repere: str = "",
    nb_personnes: int = 1,
    volume: str = Volume.MOYEN,
) -> Domicile:
    """Auto-inscription d'un futur client depuis le site public.

    Crée le client (réutilisé s'il existe déjà par téléphone) et un domicile en statut
    **Prospect**, à partir d'une **position approximative** (épingle sur carte) : la précision
    GPS n'est pas garantie (`precision_gps=None`). Un **agent** passera confirmer la position
    exacte (< 15 m) et coller le QR — la pose du QR n'est donc pas faite ici.
    """
    if volume not in Volume.values:
        raise ErreurValidation(f"Volume inconnu : {volume!r}")

    client = Client.objects.filter(telephone=telephone).first()
    if client is None:
        client = Client(nom=nom, telephone=telephone, email=email)
        client.full_clean()
        client.save()

    domicile = Domicile(
        client=client,
        position=position,
        precision_gps=None,  # approximative : à confirmer par l'agent sur place
        zone=zone_pour_point(position),
        repere=repere,
        nb_personnes=nb_personnes,
        volume=volume,
        statut=StatutCycleVie.PROSPECT,
    )
    domicile.save()
    return domicile


def signaler_absence(*, domicile: Domicile, debut, fin, motif: str = "", par=None) -> Absence:
    """Signalement d'absence par le client (app Client, §9) — **non appliqué** tout de suite.

    Crée une absence `confirmee=False` : l'administrateur/superviseur la traite ensuite
    (l'applique ou la refuse). Les dates doivent être cohérentes (`fin >= debut`).
    """
    if fin < debut:
        raise ErreurValidation("La fin de l'absence doit être après son début.")
    return Absence.objects.create(
        domicile=domicile, debut=debut, fin=fin, motif=motif, saisie_par=par, confirmee=False
    )
