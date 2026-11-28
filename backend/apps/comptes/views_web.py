"""Connexion / déconnexion du back-office web (gérants : administrateur / superviseur).

Identifiant = téléphone (E.164) + mot de passe. Seuls les rôles habilités au back-office
(`ROLES_WEB`) ou un super-user peuvent ouvrir une session ; les autres comptes (client,
agent, collecteur) sont refusés. Avec `EXIGER_2FA`, un code TOTP est exigé
avant toute ouverture de session (enrôlement guidé à la première connexion).
"""

from __future__ import annotations

import base64
import io
import time

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from apps.comptes.models import ROLES_WEB


def _destination(request, defaut: str | None = None) -> str:
    """URL de redirection après connexion : `next` si sûr (même hôte), sinon l'accueil gérant.

    L'accueil par défaut est `LOGIN_REDIRECT_URL` (= /gestion/) : la racine « / » sert
    désormais l'interface client (SPA), pas le back-office.
    """
    defaut = defaut or settings.LOGIN_REDIRECT_URL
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
    if user.is_authenticated and (user.is_superuser or getattr(user, "role", None) in ROLES_WEB) and (
        not settings.EXIGER_2FA or user.is_verified()
    ):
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
        elif settings.EXIGER_2FA:
            request.session.cycle_key()
            request.session["pre2fa"] = {
                "pk": str(compte.pk), "backend": compte.backend, "t": time.time(),
                "next": _destination(request),
            }
            return redirect("comptes_web:double-facteur")
        else:
            login(request, compte)
            return redirect(_destination(request))
    return render(request, "connexion.html", contexte)


#: Durée de validité de l'étape « mot de passe correct, code attendu ».
_PRE2FA_S = 300


@require_http_methods(["GET", "POST"])
def double_facteur(request):
    """Second facteur : saisie du code, ou enrôlement TOTP à la première connexion."""
    from django_otp import login as otp_login
    from django_otp.plugins.otp_totp.models import TOTPDevice

    from apps.comptes.models import Utilisateur

    pre = request.session.get("pre2fa")
    if not pre or time.time() - pre["t"] > _PRE2FA_S:
        request.session.pop("pre2fa", None)
        return redirect("comptes_web:connexion")
    compte = Utilisateur.objects.filter(pk=pre["pk"], is_active=True).first()
    if compte is None or not (compte.is_superuser or compte.role in ROLES_WEB):
        request.session.pop("pre2fa", None)
        return redirect("comptes_web:connexion")

    appareil = TOTPDevice.objects.filter(user=compte, confirmed=True).first()
    enrolement = appareil is None
    if enrolement:
        # Jamais de second enrôlement ici dès qu'un appareil confirmé existe.
        appareil = TOTPDevice.objects.filter(user=compte, confirmed=False).first()
        if appareil is None:
            appareil = TOTPDevice.objects.create(user=compte, name="Téléphone", confirmed=False)

    contexte = {"enrolement": enrolement}
    if request.method == "POST":
        code = (request.POST.get("code") or "").replace(" ", "")
        autorise, _ = appareil.verify_is_allowed()
        if autorise and code.isdigit() and appareil.verify_token(code):
            if enrolement:
                appareil.confirmed = True
                appareil.save(update_fields=["confirmed"])
            request.session.pop("pre2fa", None)
            login(request, compte, backend=pre["backend"])
            otp_login(request, appareil)
            return redirect(pre["next"])
        contexte["erreur"] = "Code incorrect. Attends quelques secondes puis réessaie avec un nouveau code."
    if enrolement:
        import segno

        tampon = io.BytesIO()
        segno.make(appareil.config_url).save(tampon, kind="png", scale=5)
        contexte["qr"] = base64.b64encode(tampon.getvalue()).decode()
        contexte["cle"] = base64.b32encode(appareil.bin_key).decode()
    reponse = render(request, "double_facteur.html", contexte)
    reponse["Cache-Control"] = "no-store"
    return reponse


def deconnexion(request):
    """Ferme la session et renvoie vers l'écran de connexion."""
    logout(request)
    return redirect("comptes_web:connexion")
