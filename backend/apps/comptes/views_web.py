"""Connexion / déconnexion du back-office web (gérants : administrateur / superviseur).

Identifiant = téléphone (E.164) + mot de passe. Seuls les rôles habilités au back-office
(`ROLES_WEB`) ou un super-user peuvent ouvrir une session ; les autres comptes (client,
agent, collecteur) sont refusés. La 2FA (django-otp) reste une amélioration ultérieure.
"""

from __future__ import annotations

from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from apps.comptes.models import ROLES_WEB


def _destination(request, defaut: str = "/") -> str:
    """URL de redirection après connexion : `next` si sûr (même hôte), sinon l'accueil."""
    cible = request.POST.get("next") or request.GET.get("next") or ""
    if cible and url_has_allowed_host_and_scheme(
        cible, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return cible
    return defaut


@require_http_methods(["GET", "POST"])
def connexion(request):
    """Écran de connexion du back-office."""
    # Déjà connecté et habilité : on va directement au tableau de bord.
    user = request.user
    if user.is_authenticated and (user.is_superuser or getattr(user, "role", None) in ROLES_WEB):
        return redirect(_destination(request))

    contexte = {"next": request.GET.get("next", "")}
    if request.method == "POST":
        telephone = (request.POST.get("telephone") or "").strip()
        contexte["telephone"] = telephone
        contexte["next"] = request.POST.get("next", "")
        compte = authenticate(request, username=telephone, password=request.POST.get("password") or "")
        if compte is None:
            contexte["erreur"] = "Téléphone ou mot de passe incorrect."
        elif not (compte.is_superuser or compte.role in ROLES_WEB):
            contexte["erreur"] = "Ce compte n'a pas accès au back-office (réservé au personnel de gestion)."
        else:
            login(request, compte)
            return redirect(_destination(request))
    return render(request, "connexion.html", contexte)


def deconnexion(request):
    """Ferme la session et renvoie vers l'écran de connexion."""
    logout(request)
    return redirect("comptes_web:connexion")
