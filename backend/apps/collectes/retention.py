"""Purge des photos de preuve après la durée de rétention (§9, confidentialité/coût).

Les photos de terrain (preuve d'un passage/incident, jauge de la prise de service) sont des
**clés d'objets** vers un bucket (MinIO/S3). Passé `settings.RETENTION_PHOTOS_MOIS`, on
**supprime le fichier** du stockage et on **vide la clé** en base : le passage reste (chiffres,
audit), mais l'image — donnée personnelle potentielle — ne traîne plus.

Rejouable et idempotent : une fois la clé vidée, la ligne n'est plus sélectionnée. La photo
d'entrée d'un domicile (`Domicile.photo_entree`) n'est **pas** concernée : c'est une donnée de
référence qui aide le collecteur à trouver la maison, pas une preuve datée.
"""

from __future__ import annotations

import datetime as dt
import logging

from dateutil.relativedelta import relativedelta
from django.conf import settings
from django.core.files.storage import default_storage
from django.utils import timezone

from apps.collectes.models import Passage, PriseService

logger = logging.getLogger("ecocity.collectes.retention")


def _seuil(avant: dt.datetime | None) -> dt.datetime:
    if avant is not None:
        return avant
    mois = int(getattr(settings, "RETENTION_PHOTOS_MOIS", 12))
    return timezone.now() - relativedelta(months=mois)


def _supprimer_objet(cle: str) -> bool:
    """Supprime l'objet du stockage. Retourne True s'il existait, False sinon."""
    if not cle:
        return False
    try:
        if default_storage.exists(cle):
            default_storage.delete(cle)
            return True
    except Exception:  # noqa: BLE001 — un objet déjà absent ne doit pas bloquer la purge
        logger.warning("Purge photo : suppression impossible pour %s", cle, exc_info=True)
    return False


def purger_photos(avant: dt.datetime | None = None, *, dry_run: bool = False) -> dict:
    """Purge les photos de preuve créées avant le seuil de rétention.

    `avant` force une date limite (sinon : maintenant − RETENTION_PHOTOS_MOIS). `dry_run`
    compte sans rien supprimer. Retourne un récapitulatif chiffré.
    """
    seuil = _seuil(avant)
    rapport = {"seuil": seuil.isoformat(), "passages": 0, "prises": 0, "objets_supprimes": 0, "dry_run": dry_run}

    passages = Passage.objects.filter(cree_le__lt=seuil).exclude(photo="").only("id", "photo")
    for passage in passages.iterator():
        rapport["passages"] += 1
        if dry_run:
            continue
        if _supprimer_objet(passage.photo):
            rapport["objets_supprimes"] += 1
        passage.photo = ""
        passage.save(update_fields=["photo", "modifie_le"])

    prises = PriseService.objects.filter(cree_le__lt=seuil).exclude(photo_jauge="").only("id", "photo_jauge")
    for prise in prises.iterator():
        rapport["prises"] += 1
        if dry_run:
            continue
        if _supprimer_objet(prise.photo_jauge):
            rapport["objets_supprimes"] += 1
        prise.photo_jauge = ""
        prise.save(update_fields=["photo_jauge", "modifie_le"])

    logger.info("Purge photos (dry_run=%s) : %s", dry_run, rapport)
    return rapport
