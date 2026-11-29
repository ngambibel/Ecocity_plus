"""Finances par ville : registre interne, solde CamPay réel, et **retraits sécurisés**.

Décisions (cahier §9, décision 2026-11-29) :
- **Registre interne par ville** : le montant retirable d'une ville = encaissements **Mobile
  Money confirmés** de la ville − retraits déjà engagés (en attente ou confirmés). Chaque ville
  ne retire donc que **son** argent, bien que le compte CamPay soit unique et global.
- Le **solde CamPay global réel** (`solde()` du fournisseur) est affiché en **référence** partagée.
- Un retrait est un **décaissement Mobile Money** vers un numéro **saisi par le gérant**, protégé
  par un **code Google Authenticator (TOTP)**. Après **3 échecs**, le retrait est **bloqué 1 h**.

Garde-fous argent réel : la trace (`Retrait`) est écrite **avant** l'appel réseau, l'appel au
fournisseur est **hors transaction** (cahier §1.8), et la ville est verrouillée le temps de
vérifier le plafond et de réserver le montant (anti double-retrait concurrent).
"""

from __future__ import annotations

import logging
import time

from django.core.cache import cache
from django.db import transaction
from django.db.models import Sum

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.comptes.acces import acces_global
from apps.comptes.models import Role
from apps.core.exceptions import (
    ErreurAutorisation,
    ErreurConflit,
    ErreurMetier,
    ErreurValidation,
)
from apps.core.money import valider_fcfa
from apps.integrations import registry
from apps.integrations.ports import PaiementIncertain, PaiementRefuse, SoldeFournisseur
from apps.paiements.models import (
    MoyenPaiement,
    Paiement,
    Retrait,
    StatutPaiement,
    StatutRetrait,
)
from apps.paiements.references import nouvelle_reference

logger = logging.getLogger("ecocity.paiements")

#: Nombre d'essais de code TOTP avant blocage, et durée du blocage (scénario : 3 essais, 1 h).
MAX_ESSAIS_RETRAIT = 3
VERROU_RETRAIT_SECONDES = 60 * 60
#: Durée de mise en cache du solde CamPay réel (évite un appel réseau à chaque affichage).
TTL_SOLDE_CAMPAY = 60


# --- Registre interne par ville ----------------------------------------------
def solde_ville(ville) -> dict:
    """Registre interne d'une ville : encaissé Mobile Money confirmé − retraits engagés.

    `disponible` est le montant **retirable** par le gérant. Les retraits en attente sont
    déjà déduits (réservation), pour qu'un retrait en cours ne puisse pas être redépensé.
    """
    encaisse = (
        Paiement.objects.filter(
            client__ville=ville, moyen=MoyenPaiement.MOBILE_MONEY, statut=StatutPaiement.CONFIRME
        ).aggregate(t=Sum("montant"))["t"]
        or 0
    )
    retire = (
        Retrait.objects.filter(
            ville=ville, statut__in=[StatutRetrait.EN_ATTENTE, StatutRetrait.CONFIRME]
        ).aggregate(t=Sum("montant"))["t"]
        or 0
    )
    return {"encaisse": encaisse, "retire": retire, "disponible": max(0, encaisse - retire)}


def solde_campay_global(*, force: bool = False) -> SoldeFournisseur | None:
    """Solde **réel** du compte CamPay (global), mis en cache brièvement. None si indisponible.

    Lecture seule, best-effort : une erreur fournisseur ne doit jamais empêcher l'affichage du
    tableau de bord (on renvoie None, le gérant voit « indisponible »).
    """
    if not force:
        en_cache = cache.get("campay:solde")
        if en_cache is not None:
            return en_cache
    try:
        solde = registry.passerelle("paiement").solde()
    except Exception:  # noqa: BLE001 — jamais bloquant pour l'affichage
        logger.warning("Solde CamPay indisponible.", exc_info=True)
        return None
    cache.set("campay:solde", solde, TTL_SOLDE_CAMPAY)
    return solde


# --- Verrou anti-force brute du code de retrait ------------------------------
def _cle_essais(user) -> str:
    return f"retrait:essais:{user.pk}"


def _cle_verrou(user) -> str:
    return f"retrait:verrou:{user.pk}"


def secondes_avant_deverrouillage(user) -> int:
    """Secondes restantes avant de pouvoir réessayer un retrait (0 si non bloqué)."""
    jusqua = cache.get(_cle_verrou(user))
    if not jusqua:
        return 0
    return max(0, int(jusqua - time.time()))


def _enregistrer_echec(user) -> int:
    """Incrémente le compteur d'échecs ; pose le verrou 1 h au 3e. Renvoie le nombre d'échecs."""
    essais = (cache.get(_cle_essais(user)) or 0) + 1
    cache.set(_cle_essais(user), essais, VERROU_RETRAIT_SECONDES)
    if essais >= MAX_ESSAIS_RETRAIT:
        cache.set(_cle_verrou(user), time.time() + VERROU_RETRAIT_SECONDES, VERROU_RETRAIT_SECONDES)
        cache.delete(_cle_essais(user))
    return essais


def _reinitialiser_essais(user) -> None:
    cache.delete(_cle_essais(user))
    cache.delete(_cle_verrou(user))


def _verifier_totp(user, code: str) -> bool:
    """Vrai si `code` est un TOTP valide pour l'appareil Google Authenticator confirmé de `user`."""
    from django_otp.plugins.otp_totp.models import TOTPDevice

    appareil = TOTPDevice.objects.filter(user=user, confirmed=True).first()
    if appareil is None:
        raise ErreurMetier(
            "Authentification Google Authenticator non configurée : activez la 2FA à la connexion."
        )
    return bool(code and code.strip().isdigit() and appareil.verify_token(code.strip()))


def _valider_beneficiaire(numero: str) -> str:
    numero = (numero or "").strip().replace(" ", "")
    chiffres = numero.lstrip("+")
    if not chiffres.isdigit() or not (8 <= len(chiffres) <= 15):
        raise ErreurValidation("Numéro de téléphone bénéficiaire invalide.")
    return numero


# --- Retrait sécurisé --------------------------------------------------------
def demander_retrait(
    *,
    gerant,
    montant,
    beneficiaire: str,
    code_totp: str,
    operateur: str = "",
    ville=None,
    adresse_ip: str | None = None,
) -> Retrait:
    """Demande un retrait pour la ville du gérant, après vérification du code Google Authenticator.

    Étapes : rôle & ville → verrou anti-force brute → **TOTP** (3 échecs = blocage 1 h) → plafond
    du registre interne (sous verrou de ville) → trace `Retrait` → **décaissement CamPay hors
    transaction**. Lève une erreur métier explicite à chaque refus.
    """
    # 1) Rôle : réservé aux gérants (superviseurs) et administrateurs.
    role = getattr(gerant, "role", None)
    if not (role == Role.SUPERVISEUR or acces_global(gerant)):
        raise ErreurAutorisation("Seul un gérant peut effectuer un retrait.")

    # 2) Ville : celle du gérant (un gérant ne retire que pour sa ville). L'admin global doit la
    #    préciser explicitement (il n'est rattaché à aucune ville).
    ville = ville or getattr(gerant, "ville", None)
    if ville is None:
        raise ErreurAutorisation("Compte sans ville : retrait impossible.")
    if not acces_global(gerant) and getattr(gerant, "ville_id", None) != ville.pk:
        raise ErreurAutorisation("Retrait limité à votre ville.")

    # 3) Blocage en cours ?
    reste = secondes_avant_deverrouillage(gerant)
    if reste > 0:
        raise ErreurAutorisation(
            f"Trop d'échecs du code. Réessayez dans {reste // 60 + 1} minute(s)."
        )

    # 4) Code Google Authenticator (TOTP). Échec → compteur + éventuel blocage.
    if not _verifier_totp(gerant, code_totp):
        essais = _enregistrer_echec(gerant)
        journaliser(
            acteur=gerant, action=Action.RETRAIT_ECHEC_2FA,
            apres={"ville": str(ville.pk), "essais": essais}, adresse_ip=adresse_ip,
        )
        restants = MAX_ESSAIS_RETRAIT - essais
        if restants <= 0:
            raise ErreurAutorisation("Code invalide : retrait bloqué 1 h après 3 échecs.")
        raise ErreurAutorisation(
            f"Code Google Authenticator invalide. Essai(s) restant(s) : {restants}."
        )
    _reinitialiser_essais(gerant)

    # 5) Validation du montant et du bénéficiaire.
    montant = valider_fcfa(montant)
    if montant <= 0:
        raise ErreurValidation("Montant de retrait invalide.")
    beneficiaire = _valider_beneficiaire(beneficiaire)

    # 6) Plafond du registre interne, **sous verrou de ville** (anti double-retrait concurrent) :
    #    on recalcule le disponible et on réserve le montant en créant la trace, le tout atomique.
    from apps.zones.models import Ville

    with transaction.atomic():
        Ville.objects.select_for_update().get(pk=ville.pk)
        disponible = solde_ville(ville)["disponible"]
        if montant > disponible:
            raise ErreurConflit(
                f"Montant supérieur au solde retirable de la ville "
                f"({montant} FCFA demandés, {disponible} FCFA disponibles)."
            )
        retrait = Retrait.objects.create(
            ville=ville, montant=montant, beneficiaire=beneficiaire, operateur=operateur or "",
            statut=StatutRetrait.EN_ATTENTE, reference_interne=nouvelle_reference("RET"),
            demande_par=gerant,
        )

    # 7) Décaissement réel **hors transaction** (appel réseau au fournisseur, cahier §1.8).
    try:
        resultat = registry.passerelle("paiement").decaisser(
            reference=retrait.reference_interne,
            telephone=beneficiaire,
            montant=montant,
            description=f"Retrait EcoCity — {ville.nom}",
        )
    except PaiementIncertain:
        # L'argent est **peut-être** parti : on garde « en attente » (montant réservé), à
        # réconcilier. On ne rejoue jamais un décaissement incertain automatiquement.
        logger.error("Retrait %s : issue incertaine chez CamPay.", retrait.reference_interne)
        return retrait
    except (PaiementRefuse, ErreurMetier) as exc:
        Retrait.objects.filter(pk=retrait.pk, statut=StatutRetrait.EN_ATTENTE).update(
            statut=StatutRetrait.ECHOUE, erreur=str(exc)
        )
        if isinstance(exc, ErreurMetier):
            raise
        raise ErreurConflit("Le retrait n'a pas pu être lancé. Vérifiez le numéro et réessayez.") from exc

    # 8) Lancé : on enregistre la référence fournisseur (statut reste « en attente » jusqu'à
    #    confirmation). Journalisation de l'action sensible.
    Retrait.objects.filter(pk=retrait.pk, reference="").update(
        reference=resultat.reference_externe
    )
    retrait.refresh_from_db()
    journaliser(
        acteur=gerant, action=Action.RETRAIT, objet=retrait,
        apres={
            "montant": montant, "beneficiaire": beneficiaire, "ville": str(ville.pk),
            "reference": retrait.reference_interne,
        },
        adresse_ip=adresse_ip,
    )
    return retrait
