"""Services de tarification : proposition, validation du plancher, fiche en vigueur."""

from __future__ import annotations

import datetime as dt

from django.db import transaction

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.clients.models import Domicile
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.tarification.models import FicheTarifaire, StatutFiche


def _sous_le_plancher(domicile: Domicile, montant: int) -> bool:
    """Vrai si le montant est sous le prix plancher de la zone du domicile."""
    if domicile.zone_id is None:
        return True  # hors zone : pas de plancher connu -> validation administrateur
    return montant < domicile.zone.prix_plancher


@transaction.atomic
def proposer_tarif(
    *,
    domicile: Domicile,
    montant_mensuel: int,
    auteur,
    remise_pct: int = 0,
    motif: str = "",
    applicable_a_partir_du: dt.date | None = None,
    adresse_ip: str | None = None,
) -> FicheTarifaire:
    """Propose un tarif. Sous le plancher (ou hors zone) → en attente de l'administrateur ;
    sinon validé d'emblée. Toute proposition est journalisée (action sensible §11).
    """
    en_attente = _sous_le_plancher(domicile, montant_mensuel)
    fiche = FicheTarifaire(
        domicile=domicile,
        montant_mensuel=montant_mensuel,
        remise_pct=remise_pct,
        motif=motif,
        auteur=auteur,
        statut=StatutFiche.EN_ATTENTE if en_attente else StatutFiche.VALIDEE,
        validee_par=None if en_attente else auteur,
        applicable_a_partir_du=applicable_a_partir_du or aujourdhui(),
    )
    fiche.full_clean()
    fiche.save()
    journaliser(
        acteur=auteur, action=Action.MODIF_TARIF, objet=fiche,
        apres={"montant_mensuel": montant_mensuel, "statut": fiche.statut},
        adresse_ip=adresse_ip,
    )
    return fiche


@transaction.atomic
def valider_fiche(fiche: FicheTarifaire, *, par, adresse_ip: str | None = None) -> FicheTarifaire:
    """L'administrateur valide une fiche en attente (seul lui peut passer sous le plancher)."""
    if fiche.statut != StatutFiche.EN_ATTENTE:
        raise ErreurConflit("Seule une fiche en attente peut être validée.")
    avant = {"statut": fiche.statut}
    fiche.statut = StatutFiche.VALIDEE
    fiche.validee_par = par
    fiche.save(update_fields=["statut", "validee_par", "modifie_le"])
    journaliser(
        acteur=par, action=Action.MODIF_TARIF, objet=fiche,
        avant=avant, apres={"statut": fiche.statut}, adresse_ip=adresse_ip,
    )
    return fiche


@transaction.atomic
def refuser_fiche(fiche: FicheTarifaire, *, par, motif: str, adresse_ip: str | None = None) -> FicheTarifaire:
    if fiche.statut != StatutFiche.EN_ATTENTE:
        raise ErreurConflit("Seule une fiche en attente peut être refusée.")
    if not motif:
        raise ErreurValidation("Un refus exige un motif.")
    fiche.statut = StatutFiche.REFUSEE
    fiche.validee_par = par
    fiche.motif = motif
    fiche.save(update_fields=["statut", "validee_par", "motif", "modifie_le"])
    journaliser(
        acteur=par, action=Action.MODIF_TARIF, objet=fiche,
        apres={"statut": fiche.statut, "motif": motif}, adresse_ip=adresse_ip,
    )
    return fiche


def fiche_en_vigueur(domicile: Domicile, *, le: dt.date | None = None) -> FicheTarifaire | None:
    """La fiche validée applicable à la date `le` (par défaut aujourd'hui), ou None.

    « Une seule fiche en vigueur par domicile » : on prend la plus récente des fiches
    validées déjà applicables.
    """
    le = le or aujourdhui()
    return (
        FicheTarifaire.objects.filter(
            domicile=domicile, statut=StatutFiche.VALIDEE, applicable_a_partir_du__lte=le
        )
        .order_by("-applicable_a_partir_du", "-cree_le")
        .first()
    )
