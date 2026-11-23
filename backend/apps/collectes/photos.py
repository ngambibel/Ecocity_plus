"""Dépôt des photos de terrain : data URL reçue de l'app → fichier du stockage, clé en base.

L'image est décodée puis **réencodée** en JPEG : type garanti, métadonnées EXIF retirées,
taille bornée. Une clé fournie par l'appelant est refusée (elle viserait la photo d'autrui).
"""

from __future__ import annotations

import base64
import binascii
import io
import uuid
import warnings
from contextlib import contextmanager

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image, ImageOps

from apps.core.exceptions import ErreurValidation

TAILLE_MAX = 8 * 1024 * 1024
PIXELS_MAX = 50_000_000
COTE_MAX = 1600


class _Depot:
    def __init__(self, cle: str):
        self.cle = cle
        self.garder = False

    def conserver_si(self, cle_en_base: str) -> None:
        """Garde le fichier si la base le référence (faux pour une synchro rejouée)."""
        self.garder = bool(self.cle) and cle_en_base == self.cle


def _jpeg(valeur: str) -> bytes:
    entete, sep, donnees = valeur.partition(",")
    if not sep or not entete.startswith("data:image/") or not entete.endswith(";base64"):
        raise ErreurValidation("Photo invalide.")
    if len(donnees) > TAILLE_MAX * 4 // 3 + 4:
        raise ErreurValidation("Photo trop volumineuse.")
    try:
        brut = base64.b64decode(donnees, validate=True)
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            image = Image.open(io.BytesIO(brut), formats=("JPEG", "PNG", "WEBP"))
            if image.width * image.height > PIXELS_MAX:
                raise ErreurValidation("Photo trop volumineuse.")
            image = ImageOps.exif_transpose(image).convert("RGB")
    except ErreurValidation:
        raise
    except (binascii.Error, OSError, ValueError, SyntaxError, Image.DecompressionBombError, Warning) as exc:
        raise ErreurValidation("Photo invalide.") from exc
    image.thumbnail((COTE_MAX, COTE_MAX))
    sortie = io.BytesIO()
    image.save(sortie, "JPEG", quality=75, optimize=True)
    return sortie.getvalue()


@contextmanager
def photo_stockee(valeur: str, dossier: str):
    """Stocke la photo ; la supprime si le bloc échoue ou si la base ne la référence pas."""
    cle = ""
    if valeur:
        nom = f"photos/{dossier}/{timezone.now():%Y/%m}/{uuid.uuid4().hex}.jpg"
        cle = default_storage.save(nom, ContentFile(_jpeg(valeur)))
    depot = _Depot(cle)
    try:
        yield depot
    finally:
        if cle and not depot.garder:
            default_storage.delete(cle)
