"""API agent : ajout de tricycles et de collecteurs depuis l'app mobile (Étape 9, extension).

L'agent commercial enrôle sur le terrain. Ces endpoints lui permettent aussi d'ajouter un
tricycle et un collecteur, **toujours cadrés à sa ville** : la ville n'est jamais fournie par
le client, elle est **forcée** à `request.user.ville`. Les règles métier vivent dans les
services (`flotte.services`, `comptes.services`) ; la vue ne fait que valider l'entrée.
"""

from __future__ import annotations

from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comptes.acces import assert_meme_ville
from apps.comptes.permissions import EstAgent
from apps.comptes.services import creer_collecteur
from apps.core.backoffice import adresse_ip
from apps.core.exceptions import ErreurValidation
from apps.flotte.models import Tricycle
from apps.flotte.services import affecter_tricycle_attitre, creer_tricycle


def _ville_de_l_agent(request):
    """Ville de l'agent, obligatoire (un agent sans ville ne peut rien créer)."""
    ville = getattr(request.user, "ville", None)
    if ville is None:
        raise ErreurValidation("Votre compte n'est rattaché à aucune ville : contactez un gérant.")
    return ville


class AgentTricyclesView(APIView):
    """GET : tricycles de la ville de l'agent. POST : crée un tricycle dans sa ville."""

    permission_classes = [EstAgent]

    def get(self, request):
        ville = _ville_de_l_agent(request)
        tricycles = Tricycle.objects.filter(ville=ville, actif=True).order_by("code")
        return Response([
            {
                "id": str(t.pk),
                "code": t.code,
                "immatriculation": t.immatriculation,
                "statut": t.statut,
                "disponible": t.disponible,
                "collecteur_attitre": str(t.collecteur_attitre_id) if t.collecteur_attitre_id else None,
            }
            for t in tricycles
        ])

    def post(self, request):
        ville = _ville_de_l_agent(request)
        d = request.data
        tricycle = creer_tricycle(
            ville=ville,
            code=(d.get("code") or "").strip(),
            immatriculation=(d.get("immatriculation") or "").strip(),
            cout_acquisition=int(d.get("cout_acquisition") or 0),
            acteur=request.user, adresse_ip=adresse_ip(request),
        )
        return Response(
            {"id": str(tricycle.pk), "code": tricycle.code, "statut": tricycle.statut},
            status=201,
        )


class AgentCollecteursView(APIView):
    """POST : crée un collecteur dans la ville de l'agent (+ tricycle attitré optionnel)."""

    permission_classes = [EstAgent]

    def post(self, request):
        ville = _ville_de_l_agent(request)
        d = request.data
        collecteur = creer_collecteur(
            ville=ville,
            telephone=(d.get("telephone") or "").strip(),
            nom=(d.get("nom") or "").strip(),
            mot_de_passe=d.get("mot_de_passe") or "",
            acteur=request.user, adresse_ip=adresse_ip(request),
        )
        tricycle_id = d.get("tricycle_id")
        attitre = None
        if tricycle_id:
            tricycle = get_object_or_404(Tricycle, pk=tricycle_id)
            assert_meme_ville(request.user, tricycle, chemin="ville")
            affecter_tricycle_attitre(
                tricycle, collecteur, acteur=request.user, adresse_ip=adresse_ip(request)
            )
            attitre = tricycle.code
        return Response(
            {
                "id": str(collecteur.pk),
                "nom": collecteur.nom,
                "telephone": collecteur.telephone,
                "tricycle_attitre": attitre,
            },
            status=201,
        )
