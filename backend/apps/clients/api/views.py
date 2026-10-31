"""API du compte client (namespace /api/v1/moi/, §7).

Les vues ne portent pas de règle métier : validation d'entrée puis appel des services.
Le compte client est relié aux clients par son **téléphone** (pas de FK).
"""

from __future__ import annotations

from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from apps.clients.api.serializers import domicile_pour_renouvellement
from apps.clients.services import resoudre_qr_pour_compte
from apps.comptes.permissions import EstClient
from apps.core.exceptions import ErreurValidation


class _ResolutionQrThrottle(UserRateThrottle):
    """~10 scans/min par compte (anti-abus de l'énumération de QR)."""

    scope = "qr_resolve"

    def get_rate(self):
        return "10/min"


class ResoudreQrView(APIView):
    """POST /api/v1/moi/qr/resoudre/ — résout un QR scanné vers un domicile du compte."""

    permission_classes = [EstClient]
    throttle_classes = [_ResolutionQrThrottle]

    def post(self, request):
        jeton = (request.data.get("jeton") or "").strip()
        if not jeton:
            raise ErreurValidation("Jeton requis.")
        domicile = resoudre_qr_pour_compte(jeton, request.user)
        return Response(domicile_pour_renouvellement(domicile))
