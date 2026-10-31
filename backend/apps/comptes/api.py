"""Authentification JWT enrichie pour les apps mobiles.

Le jeton d'accès porte le **rôle** (et `peut_voir_montants`) afin que l'app Personnel
route l'utilisateur vers le bon écran sans appel supplémentaire. Les claims restent
indicatifs : l'autorisation réelle est toujours vérifiée côté serveur (permissions DRF).
"""

from __future__ import annotations

from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView


class JetonAvecRoleSerializer(TokenObtainPairSerializer):
    """Ajoute le rôle, le nom et `peut_voir_montants` aux claims du jeton."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["nom"] = user.nom
        token["peut_voir_montants"] = user.peut_voir_montants
        return token


class ObtenirJetonView(TokenObtainPairView):
    """`POST /api/v1/auth/token/` — jetons JWT enrichis du rôle."""

    serializer_class = JetonAvecRoleSerializer
