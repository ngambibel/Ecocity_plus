"""Utilitaires transverses du back-office.

`acteur_courant` : renvoie l'utilisateur connecté (l'écran de connexion web est branché et
le back-office est protégé par `ExigerConnexionBackOffice`, donc `request.user` est toujours
un gérant authentifié sur ces pages). Renvoie `None` hors session.
"""

from __future__ import annotations

from apps.comptes.models import Utilisateur


def acteur_courant(request) -> Utilisateur | None:
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return user
    return None


def adresse_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
