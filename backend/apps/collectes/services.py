"""Services terrain du collecteur (scénario §6, §10).

Règles fortes (anti-fraude et robustesse hors ligne) :
- **Géorepérage 50 m** : un passage « collecté » exige d'être à moins de 50 m du domicile.
- **Horodatage** : le serveur rejette un passage dont la date (heure de Douala) ne tombe pas
  le jour de la tournée.
- **Idempotence** : l'identifiant généré par l'appareil est unique ; rejouer une synchro ne
  crée jamais de doublon.
- **QR désactivé refusé** ; validation par **photo** marquée « suspect » (contrôle superviseur).
"""

from __future__ import annotations

import datetime as dt

from django.db import transaction
from django.utils import timezone

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.clients.models import QrCode, StatutQr
from apps.collectes.models import (
    STATUTS_INCIDENT,
    DecisionAbsence,
    DecisionAbsenceCollecte,
    MethodePassage,
    Passage,
    PriseService,
    StatutPassage,
    VidageDecharge,
)
from apps.core.dates import FUSEAU_DOUALA, maintenant
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.core.geo import distance_points_m
from apps.integrations.registry import passerelle
from apps.planification.models import (
    CollectePlanifiee,
    StatutCollecte,
    StatutTournee,
    Tournee,
    TypeCollecte,
)

#: Rayon de géorepérage (scénario §6) : la position doit être à moins de 50 m du domicile.
RAYON_GEOREPERAGE_M = 50.0
_UN_JOUR = dt.timedelta(days=1)


def _jour_local(horodatage: dt.datetime) -> dt.date:
    return timezone.localtime(horodatage, FUSEAU_DOUALA).date()


def _prochain_jour_zone(zone, apres: dt.date) -> dt.date:
    jour = apres + _UN_JOUR
    for _ in range(60):
        if jour.weekday() in zone.jours:
            return jour
        jour += _UN_JOUR
    return apres + _UN_JOUR  # repli : lendemain


# --- Prise et fin de service -------------------------------------------------
@transaction.atomic
def prendre_service(*, tournee: Tournee, collecteur, km_depart: int, checklist: dict, photo_jauge: str = "") -> PriseService:
    """Démarre la journée. Un point « rouge » de la check-list **bloque le départ** (§6)."""
    rouges = [k for k, v in checklist.items() if v is False or v == "rouge"]
    if rouges:
        raise ErreurValidation(f"Check-list : point(s) bloquant(s) — {', '.join(rouges)}.")
    if hasattr(tournee, "prise_service"):
        raise ErreurConflit("La prise de service existe déjà pour cette tournée.")
    prise = PriseService.objects.create(
        tournee=tournee, collecteur=collecteur, km_depart=km_depart,
        checklist=checklist, photo_jauge=photo_jauge, debut=maintenant(),
    )
    tournee.statut = StatutTournee.EN_COURS
    tournee.save(update_fields=["statut", "modifie_le"])
    return prise


@transaction.atomic
def cloturer_service(prise: PriseService, *, km_arrivee: int) -> int:
    """Clôture la tournée. Les arrêts non visités passent en **manquée** (faute entreprise, §6)."""
    prise.km_arrivee = km_arrivee
    prise.fin = maintenant()
    prise.save(update_fields=["km_arrivee", "fin", "modifie_le"])

    manquees = CollectePlanifiee.objects.filter(
        tournee=prise.tournee, statut=StatutCollecte.PLANIFIEE
    ).update(statut=StatutCollecte.MANQUEE)

    prise.tournee.statut = StatutTournee.CLOTUREE
    prise.tournee.save(update_fields=["statut", "modifie_le"])
    return manquees


# --- Ordonnancement (veille 20 h) --------------------------------------------
@transaction.atomic
def ordonner_tournee(tournee: Tournee, *, depot) -> list[CollectePlanifiee]:
    """Ordonne les arrêts par plus proche voisin depuis le dépôt (port itinéraire)."""
    collectes = list(
        tournee.collectes.filter(statut=StatutCollecte.PLANIFIEE).select_related("domicile")
    )
    if not collectes:
        return []
    arrets = [(c.domicile.position.x, c.domicile.position.y) for c in collectes]
    ordre = passerelle("itineraire").ordonner(depart=(depot.x, depot.y), arrets=arrets)
    for rang, index in enumerate(ordre, start=1):
        collectes[index].ordre = rang
        collectes[index].save(update_fields=["ordre", "modifie_le"])
    tournee.ordre_calcule_le = maintenant()
    tournee.save(update_fields=["ordre_calcule_le", "modifie_le"])
    return sorted(collectes, key=lambda c: c.ordre)


def _depot_de_zone(zone):
    """Point de départ d'une tournée, faute de dépôt modélisé : le centroïde de la zone."""
    return zone.polygone.centroid


def ordonner_tournees_du_jour(jour: dt.date | None = None) -> list[dict]:
    """Ordonne (v2) toutes les tournées non clôturées d'un jour. À lancer la veille (20 h).

    Dépôt = centroïde de la zone (aucun garage n'est modélisé). Retourne, par tournée, le
    nombre d'arrêts et la longueur du trajet retenu vs « plus proche voisin » (gain v2).
    Rejouable : relancer recalcule l'ordre sans effet de bord.
    """
    from apps.integrations.itineraire import haversine, longueur_itineraire, plus_proche_voisin

    jour = jour or (timezone.localdate() + _UN_JOUR)
    tournees = (
        Tournee.objects.filter(date=jour)
        .exclude(statut=StatutTournee.CLOTUREE)
        .select_related("zone")
        .order_by("zone__code", "numero_voyage")
    )
    rapport: list[dict] = []
    for tournee in tournees:
        depot = _depot_de_zone(tournee.zone)
        ordonnees = ordonner_tournee(tournee, depot=depot)
        if not ordonnees:
            continue
        depart = (depot.x, depot.y)
        arrets = [(c.domicile.position.x, c.domicile.position.y) for c in ordonnees]
        longueur_v2 = longueur_itineraire(depart, arrets, list(range(len(arrets))), haversine)
        nn = plus_proche_voisin(depart, arrets, haversine)
        longueur_nn = longueur_itineraire(depart, arrets, nn, haversine)
        rapport.append({
            "tournee": tournee,
            "arrets": len(arrets),
            "longueur_m": round(longueur_v2),
            "gain_m": round(longueur_nn - longueur_v2),
        })
    return rapport


# --- Validation d'un passage -------------------------------------------------
def _controles_communs(collecte: CollectePlanifiee, *, identifiant: str, horodatage_appareil: dt.datetime, position):
    """Idempotence + horodatage le bon jour. Retourne un Passage existant ou None."""
    existant = Passage.objects.filter(identifiant_appareil=identifiant).first()
    if existant is not None:
        return existant  # synchro rejouée : aucun doublon
    if _jour_local(horodatage_appareil) != collecte.date_effective:
        raise ErreurValidation("Horodatage hors du jour de la tournée.")
    return None


@transaction.atomic
def valider_passage(
    collecte: CollectePlanifiee,
    *,
    collecteur,
    identifiant: str,
    horodatage_appareil: dt.datetime,
    position,
    precision_gps: float | None = None,
    methode: str = MethodePassage.QR,
    photo: str = "",
    appareil=None,
) -> Passage:
    """Valide une collecte comme **effectuée** (scan QR ou photo), géorepérée à 50 m."""
    deja = _controles_communs(collecte, identifiant=identifiant, horodatage_appareil=horodatage_appareil, position=position)
    if deja is not None:
        return deja

    distance = distance_points_m(position, collecte.domicile.position)
    if distance > RAYON_GEOREPERAGE_M:
        raise ErreurValidation(f"Position à {distance:.0f} m du domicile (> {RAYON_GEOREPERAGE_M:.0f} m).")

    suspect = methode == MethodePassage.PHOTO
    if suspect and not photo:
        raise ErreurValidation("La validation par photo exige une photo.")

    passage = Passage.objects.create(
        collecte=collecte, identifiant_appareil=identifiant, horodatage_appareil=horodatage_appareil,
        position=position, precision_gps=precision_gps, distance_domicile=distance,
        methode=methode, statut=StatutPassage.COLLECTE, photo=photo,
        collecteur=collecteur, appareil=appareil, suspect=suspect,
    )
    collecte.statut = StatutCollecte.EFFECTUEE
    collecte.save(update_fields=["statut", "modifie_le"])
    return passage


@transaction.atomic
def valider_par_qr(jeton: str, *, collecteur, identifiant: str, horodatage_appareil: dt.datetime, position, precision_gps=None, appareil=None) -> Passage:
    """Flux « scan du QR du domicile » : refuse un QR désactivé, résout la collecte du jour."""
    qr = QrCode.objects.filter(jeton=jeton).select_related("domicile").first()
    if qr is None or qr.statut != StatutQr.ATTRIBUE or qr.domicile_id is None:
        raise ErreurValidation("QR inconnu ou désactivé.")
    jour = _jour_local(horodatage_appareil)
    collecte = (
        CollectePlanifiee.objects.filter(
            domicile=qr.domicile, date_effective=jour, statut=StatutCollecte.PLANIFIEE
        )
        .order_by("ordre")
        .first()
    )
    if collecte is None:
        raise ErreurValidation("Aucune collecte planifiée pour ce domicile aujourd'hui.")
    return valider_passage(
        collecte, collecteur=collecteur, identifiant=identifiant,
        horodatage_appareil=horodatage_appareil, position=position, precision_gps=precision_gps,
        methode=MethodePassage.QR, appareil=appareil,
    )


# --- Incidents ---------------------------------------------------------------
@transaction.atomic
def declarer_incident(
    collecte: CollectePlanifiee,
    *,
    collecteur,
    identifiant: str,
    horodatage_appareil: dt.datetime,
    position,
    statut: str,
    photo: str,
    precision_gps: float | None = None,
    appareil=None,
):
    """Déclare un incident (photo **obligatoire**, §6). « Client absent » ouvre une décision superviseur.

    Retourne (passage, decision|None).
    """
    if statut not in STATUTS_INCIDENT:
        raise ErreurValidation(f"Statut d'incident invalide : {statut!r}.")
    if not photo:
        raise ErreurValidation("Tout incident exige une photo.")
    deja = _controles_communs(collecte, identifiant=identifiant, horodatage_appareil=horodatage_appareil, position=position)
    if deja is not None:
        return deja, getattr(deja, "decision_absence", None)

    distance = distance_points_m(position, collecte.domicile.position)
    passage = Passage.objects.create(
        collecte=collecte, identifiant_appareil=identifiant, horodatage_appareil=horodatage_appareil,
        position=position, precision_gps=precision_gps, distance_domicile=distance,
        methode=MethodePassage.PHOTO, statut=statut, photo=photo,
        collecteur=collecteur, appareil=appareil, suspect=True,
    )
    decision = None
    if statut == StatutPassage.CLIENT_ABSENT:
        # Le superviseur tranchera : comptée effectuée ou rattrapage.
        decision = DecisionAbsence.objects.create(passage=passage, decision=DecisionAbsenceCollecte.RATTRAPAGE)
    else:
        collecte.statut = StatutCollecte.MANQUEE
        collecte.save(update_fields=["statut", "modifie_le"])
    return passage, decision


@transaction.atomic
def decider_absence(decision: DecisionAbsence, *, choix: str, par, commentaire: str = "", adresse_ip=None) -> DecisionAbsence:
    """Le superviseur décide : collecte comptée effectuée, ou rattrapage planifié (§10)."""
    if choix not in DecisionAbsenceCollecte.values:
        raise ErreurValidation(f"Décision invalide : {choix!r}.")
    collecte = decision.passage.collecte
    decision.decision = choix
    decision.decide_par = par
    decision.decide_le = maintenant()
    decision.commentaire = commentaire
    decision.save(update_fields=["decision", "decide_par", "decide_le", "commentaire", "modifie_le"])

    if choix == DecisionAbsenceCollecte.EFFECTUEE:
        collecte.statut = StatutCollecte.EFFECTUEE
        collecte.save(update_fields=["statut", "modifie_le"])
    else:  # rattrapage : la collecte initiale est manquée, un rattrapage est planifié
        collecte.statut = StatutCollecte.MANQUEE
        collecte.save(update_fields=["statut", "modifie_le"])
        zone = collecte.domicile.zone
        date_rattrapage = _prochain_jour_zone(zone, collecte.date_effective) if zone else collecte.date_effective + _UN_JOUR
        CollectePlanifiee.objects.get_or_create(
            abonnement=collecte.abonnement, date_effective=date_rattrapage, type=TypeCollecte.RATTRAPAGE,
            defaults={"domicile": collecte.domicile, "date_initiale": collecte.date_initiale,
                      "statut": StatutCollecte.PLANIFIEE, "cause": "rattrapage"},
        )

    journaliser(
        acteur=par, action=Action.DECISION_ABSENT, objet=decision,
        apres={"decision": choix, "collecte": str(collecte.pk)}, adresse_ip=adresse_ip,
    )
    return decision


# --- Vidage à la décharge ----------------------------------------------------
@transaction.atomic
def enregistrer_vidage(tournee: Tournee, *, position=None) -> VidageDecharge:
    return VidageDecharge.objects.create(tournee=tournee, heure=maintenant(), position=position)
