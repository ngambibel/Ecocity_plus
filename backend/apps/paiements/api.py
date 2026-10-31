"""API paiements : webhook fournisseur (CamPay).

Le webhook est un **simple signal** : on vérifie la signature, on enregistre l'événement brut
(unique par fournisseur+identifiant), on répond **200** immédiatement, et une tâche Celery relit
le statut chez le fournisseur puis crédite. Un webhook rejoué ne crée qu'un seul événement.
"""

from __future__ import annotations

from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.integrations import registry
from apps.paiements.services import enregistrer_evenement_webhook
from apps.paiements.tasks import traiter_evenement_webhook


class WebhookCamPayView(APIView):
    """POST /api/v1/paiements/webhook/campay/ — notification de paiement CamPay."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request):
        data = registry.passerelle("paiement").verifier_webhook(
            corps=request.body, entetes=request.headers
        )
        if data is None:
            # Signature absente/invalide : on ignore sans 4xx (évite les rejeux agressifs).
            return Response(status=200)

        identifiant = str(data.get("reference") or data.get("external_reference") or "")
        reference_interne = str(data.get("external_reference") or "")
        if not identifiant:
            return Response(status=200)

        evenement, cree = enregistrer_evenement_webhook(
            fournisseur="campay", identifiant=identifiant, payload=data,
            reference_interne=reference_interne,
        )
        if cree:
            traiter_evenement_webhook.delay(str(evenement.pk))
        return Response(status=200)
