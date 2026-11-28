"""Middlewares transverses du socle."""

from __future__ import annotations

from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponseForbidden

from apps.comptes.models import ROLES_WEB

#: Préfixes d'URL accessibles **sans** session gérant : connexion, admin Django (auth propre),
#: API mobile (auth JWT/DRF), pages publiques, et assets. Tout le reste = back-office protégé.
_PREFIXES_PUBLICS = (
    "/gestion/connexion",
    "/gestion/deconnexion",
    "/admin",
    "/api/",
    "/gestion/rejoindre",   # auto-inscription publique d'un prospect
    "/static/",
    "/media/",
    "/healthz",
)


class ExigerConnexionBackOffice:
    """Réserve le back-office web aux gérants connectés (administrateur / superviseur).

    - Les chemins publics (connexion, admin Django, API, inscription publique, assets) passent.
    - Un visiteur non authentifié est redirigé vers l'écran de connexion (avec `?next=`).
    - Un compte authentifié d'un rôle non habilité (client, agent, collecteur) reçoit un 403 :
      le back-office est réservé au personnel de gestion.

    Le cloisonnement **par ville** s'applique ensuite dans les vues (via `apps.comptes.acces`) :
    un superviseur connecté ne voit que les données de sa ville.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        chemin = request.path
        if chemin.startswith("/admin") and settings.EXIGER_2FA:
            u = getattr(request, "user", None)
            if u is None or not u.is_authenticated or not u.is_verified():
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        if any(chemin == p or chemin.startswith(p) for p in _PREFIXES_PUBLICS):
            return self.get_response(request)

        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)

        if not (user.is_superuser or getattr(user, "role", None) in ROLES_WEB):
            return HttpResponseForbidden(
                "Accès réservé au personnel de gestion (administrateur ou superviseur)."
            )

        if settings.EXIGER_2FA and not user.is_verified():
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)

        return self.get_response(request)
