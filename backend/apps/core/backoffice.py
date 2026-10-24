"""Utilitaires transverses du back-office.

`acteur_courant` : renvoie l'utilisateur connecté. Tant que l'écran Connexion n'est pas
branché (sous-étape auth), on retombe sur un administrateur de secours pour que les
actions (validation de tarif, audit…) aient un acteur. À remplacer par un simple
`request.user` dès que l'authentification web est en place.
"""

from __future__ import annotations

from apps.comptes.models import Role, Utilisateur


def acteur_courant(request) -> Utilisateur | None:
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated:
        return user
    return Utilisateur.objects.filter(role=Role.ADMINISTRATEUR, is_active=True).order_by("cree_le").first()


def adresse_ip(request) -> str | None:
    xff = request.META.get("HTTP_X_FORWARDED_FOR")
    if xff:
        return xff.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")
