"""Endpoint public de version-gating : l'app demande quoi faire au démarrage (§9).

    GET /api/v1/app/version/?app=ecocity-client&plateforme=android&version=1.2.0

Les paramètres peuvent aussi arriver en en-têtes `X-App-Id`, `X-App-Plateforme`,
`X-App-Version` (la requête prime). Réponse : voir `apps.core.versions.evaluer_version`.
"""

from __future__ import annotations

from django.conf import settings
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.exceptions import ErreurValidation
from apps.core.versions import evaluer_version

PLATEFORMES = {"android", "ios", "web"}


class VersionAppView(APIView):
    """Indique à l'app si elle doit (ou peut) se mettre à jour. Public, sans jeton."""

    permission_classes = [AllowAny]

    def get(self, request):
        app = (request.query_params.get("app") or request.headers.get("X-App-Id") or "").strip()
        plateforme = (
            request.query_params.get("plateforme") or request.headers.get("X-App-Plateforme") or ""
        ).strip().lower()
        version = (
            request.query_params.get("version") or request.headers.get("X-App-Version") or ""
        ).strip()

        config = getattr(settings, "APPS_MOBILES", {})
        if app not in config:
            raise ErreurValidation("Application inconnue.")
        if plateforme not in PLATEFORMES:
            raise ErreurValidation("Plateforme invalide (android, ios ou web).")

        return Response(evaluer_version(
            app=app, plateforme=plateforme, version_installee=version or None, config=config
        ))
