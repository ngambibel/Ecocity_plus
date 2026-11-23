"""Preuve de possession du téléphone d'un compte client (code à usage unique).

Le lien compte ↔ client étant le numéro, rien n'est visible tant que ce code n'a pas été
confirmé. Le code est haché en cache, expire vite et n'admet que quelques essais.
"""

from __future__ import annotations

import logging
import secrets

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import constant_time_compare, salted_hmac

from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurConflit, ErreurValidation
from apps.integrations.registry import passerelle

logger = logging.getLogger("ecocity.comptes.verification")

TTL_CODE_S = 600
TTL_ASSISTE_S = 24 * 3600
ESSAIS_MAX = 5
ENVOIS_MAX_HEURE = 3
ESSAIS_MAX_JOUR = 20


def _cle(utilisateur, suffixe: str) -> str:
    return f"verif-tel:{utilisateur.pk}:{suffixe}"


def _hache(utilisateur, code: str) -> str:
    return salted_hmac("verif-tel", f"{utilisateur.pk}:{utilisateur.telephone}:{code}").hexdigest()


def _compter(cle: str, ttl: int) -> int:
    cache.add(cle, 0, ttl)
    try:
        return cache.incr(cle)
    except ValueError:  # expiré entre les deux
        cache.set(cle, 1, ttl)
        return 1


def _poser(utilisateur, ttl: int) -> str:
    code = f"{secrets.randbelow(10**6):06d}"
    cache.set(_cle(utilisateur, "code"), _hache(utilisateur, code), ttl)
    cache.delete(_cle(utilisateur, "essais"))
    return code


def annuler_code(utilisateur) -> None:
    cache.delete(_cle(utilisateur, "code"))


def envoyer_code(utilisateur) -> None:
    if utilisateur.telephone_verifie:
        raise ErreurConflit("Ce numéro est déjà vérifié.")
    # Compté par compte : aussi protecteur pour le numéro visé (un compte par numéro).
    if _compter(_cle(utilisateur, "envois"), 3600) > ENVOIS_MAX_HEURE:
        raise ErreurConflit("Trop de codes demandés. Réessaie dans une heure.")
    if _compter(f"verif-tel:jour:{aujourdhui()}", 24 * 3600) > settings.CODES_MAX_JOUR:
        logger.error("Plafond quotidien de codes atteint.")
        raise ErreurConflit("L'envoi de codes est momentanément indisponible. Contacte EcoCity.")
    code = _poser(utilisateur, TTL_CODE_S)
    try:
        accepte = passerelle("code").envoyer_code(
            destinataire=utilisateur.telephone, code=code
        ).accepte
    except Exception:  # noqa: BLE001 — fournisseur indisponible
        accepte = False
    if not accepte:
        annuler_code(utilisateur)
        raise ErreurConflit("L'envoi WhatsApp est indisponible. Contacte EcoCity pour obtenir un code.")


def generer_code_assiste(utilisateur) -> str:
    """Code à dicter par un administrateur, en rappelant le numéro ou en personne."""
    return _poser(utilisateur, TTL_ASSISTE_S)


def verifier_code(utilisateur, code: str) -> None:
    if utilisateur.telephone_verifie:
        return
    attendu = cache.get(_cle(utilisateur, "code"))
    if attendu is None:
        raise ErreurValidation("Code incorrect ou expiré.")
    if (
        _compter(_cle(utilisateur, "essais"), TTL_ASSISTE_S) > ESSAIS_MAX
        or _compter(_cle(utilisateur, "essais-jour"), 24 * 3600) > ESSAIS_MAX_JOUR
    ):
        annuler_code(utilisateur)
        raise ErreurValidation("Code incorrect ou expiré.")
    if not constant_time_compare(attendu, _hache(utilisateur, code.strip())):
        raise ErreurValidation("Code incorrect ou expiré.")
    annuler_code(utilisateur)
    utilisateur.telephone_verifie = True
    utilisateur.save(update_fields=["telephone_verifie", "modifie_le"])
