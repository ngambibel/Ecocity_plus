"""Authentification JWT enrichie pour les apps mobiles.

Le jeton d'accès porte le **rôle** (et `peut_voir_montants`) afin que l'app Personnel
route l'utilisateur vers le bon écran sans appel supplémentaire. Les claims restent
indicatifs : l'autorisation réelle est toujours vérifiée côté serveur (permissions DRF).
"""

from __future__ import annotations

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView


class JetonAvecRoleSerializer(TokenObtainPairSerializer):
    """Ajoute le rôle, le nom, `peut_voir_montants` et la **ville** aux claims du jeton."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["nom"] = user.nom
        token["peut_voir_montants"] = user.peut_voir_montants
        # Ville de rattachement (None = accès global : administrateur/super-user).
        token["ville_id"] = str(user.ville_id) if user.ville_id else None
        token["ville_nom"] = user.ville.nom if user.ville_id else None
        return token


class ObtenirJetonView(TokenObtainPairView):
    """`POST /api/v1/auth/token/` — jetons JWT enrichis du rôle."""

    serializer_class = JetonAvecRoleSerializer


class EnregistrerAppareilView(APIView):
    """`POST /api/v1/appareils/` — enregistre le jeton push FCM de l'appareil courant.

    Appelé par les deux apps (client et personnel) après connexion et à chaque rotation du
    jeton FCM. Corps : `identifiant_appareil`, `jeton_fcm`, `plateforme` (android/ios/web).
    """

    permission_classes = [IsAuthenticated]

    def post(self, request):
        from apps.comptes.models import Plateforme
        from apps.comptes.services import enregistrer_appareil
        from apps.core.exceptions import ErreurValidation

        d = request.data
        identifiant = (d.get("identifiant_appareil") or "").strip()
        jeton = (d.get("jeton_fcm") or "").strip()
        plateforme = (d.get("plateforme") or "").strip()
        if not identifiant or not jeton:
            raise ErreurValidation("Identifiant d'appareil et jeton FCM requis.")
        if plateforme not in Plateforme.values:
            raise ErreurValidation(f"Plateforme inconnue : {plateforme!r}.")

        appareil = enregistrer_appareil(
            utilisateur=request.user,
            identifiant_appareil=identifiant,
            jeton_fcm=jeton,
            plateforme=plateforme,
        )
        return Response({"appareil_id": str(appareil.pk), "actif": appareil.actif}, status=201)
