"""API de la livraison de gaz.

- Client (`/api/v1/moi/gaz/…`, rôle client) : voir le stock de sa ville, commander, suivre.
- Livreur (`/api/v1/livreur/…`, rôle livreur) : file des commandes (triée par proximité),
  prise, enlèvement au dépôt, livraison (encaissement espèces), carte des dépôts.

Les vues ne portent pas de règle métier : validation d'entrée puis appel des services. Le
cloisonnement par ville est garanti côté serveur (selectors + `assert_meme_ville`).
"""

from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from apps.comptes.acces import assert_meme_ville
from apps.comptes.permissions import EstClient, EstLivreur
from apps.core.backoffice import adresse_ip
from apps.core.exceptions import ErreurIntrouvable, ErreurValidation
from apps.gaz import selectors, services
from apps.gaz.api.serializers import commande_pour_livreur, commande_resume, depot_resume
from apps.gaz.models import CommandeGaz, FormatBouteille


def _domicile_du_compte(utilisateur, pk):
    from apps.clients.services import domiciles_du_compte

    domicile = domiciles_du_compte(utilisateur).filter(pk=pk).first()
    if domicile is None:
        raise ErreurIntrouvable("Domicile introuvable.")
    return domicile


# --- Client ------------------------------------------------------------------
class StockGazView(APIView):
    """GET /api/v1/moi/gaz/stock/?domicile_id= — formats et prix disponibles dans la ville."""

    permission_classes = [EstClient]

    def get(self, request):
        domicile = _domicile_du_compte(request.user, request.query_params.get("domicile_id"))
        return Response(selectors.prix_par_format(domicile.client.ville))


class CommandesGazView(APIView):
    """GET (mes commandes) / POST (nouvelle commande) /api/v1/moi/gaz/commandes/."""

    permission_classes = [EstClient]

    def get(self, request):
        commandes = selectors.commandes_du_client(request.user)[:100]
        return Response([commande_resume(c) for c in commandes])

    def post(self, request):
        d = request.data
        format = d.get("format")
        if format not in FormatBouteille.values:
            raise ErreurValidation("Format invalide (6kg, 12.5kg ou 38kg).")
        try:
            quantite = int(d.get("quantite") or 1)
        except (TypeError, ValueError) as exc:
            raise ErreurValidation("Quantité invalide.") from exc

        commande, paiement, resultat = services.creer_commande(
            utilisateur_client=request.user,
            domicile_id=d.get("domicile_id"),
            format=format,
            quantite=quantite,
            operateur=d.get("operateur"),
            adresse_ip=adresse_ip(request),
        )
        corps = commande_resume(commande)
        if paiement is not None:
            from apps.integrations import registry

            corps["paiement"] = {
                "reference": paiement.reference_interne,
                "statut": paiement.statut,
                "montant": paiement.montant,
                "lien": registry.passerelle("paiement").lien_paiement(
                    reference=paiement.reference_interne
                ),
            }
        return Response(corps, status=201)


class CommandeGazDetailView(APIView):
    """GET /api/v1/moi/gaz/commandes/<id>/ — détail d'une commande du compte."""

    permission_classes = [EstClient]

    def get(self, request, pk):
        commande = selectors.commandes_du_client(request.user).filter(pk=pk).first()
        if commande is None:
            raise ErreurIntrouvable("Commande introuvable.")
        return Response(commande_resume(commande))


# --- Livreur -----------------------------------------------------------------
def _commande_de_la_ville(user, pk) -> CommandeGaz:
    commande = (
        CommandeGaz.objects.select_related("client", "domicile", "depot").filter(pk=pk).first()
    )
    if commande is None:
        raise ErreurIntrouvable("Commande introuvable.")
    assert_meme_ville(user, commande, chemin="client.ville")
    return commande


class LivreurCommandesView(APIView):
    """GET /api/v1/livreur/commandes/?lat=&lng= — file à traiter, triée par proximité."""

    permission_classes = [EstLivreur]

    def get(self, request):
        position = None
        lat, lng = request.query_params.get("lat"), request.query_params.get("lng")
        if lat is not None and lng is not None:
            try:
                position = (float(lat), float(lng))
            except (TypeError, ValueError):
                position = None
        commandes = selectors.commandes_du_livreur(request.user, position=position)
        return Response([commande_pour_livreur(c, user=request.user) for c in commandes])


class LivreurDepotsView(APIView):
    """GET /api/v1/livreur/depots/ — dépôts partenaires de la ville (position + stock)."""

    permission_classes = [EstLivreur]

    def get(self, request):
        depots = selectors.depots_pour(request.user).prefetch_related("stocks")
        return Response([depot_resume(d) for d in depots])


class LivreurPrendreView(APIView):
    permission_classes = [EstLivreur]

    def post(self, request, pk):
        commande = _commande_de_la_ville(request.user, pk)
        commande = services.prendre(commande=commande, livreur=request.user)
        return Response(commande_pour_livreur(commande, user=request.user))


class LivreurEnleverView(APIView):
    permission_classes = [EstLivreur]

    def post(self, request, pk):
        commande = _commande_de_la_ville(request.user, pk)
        depot_id = request.data.get("depot_id") or commande.depot_id
        commande = services.enlever_au_depot(
            commande=commande, livreur=request.user, depot_id=depot_id
        )
        return Response(commande_pour_livreur(commande, user=request.user))


class LivreurLivrerView(APIView):
    permission_classes = [EstLivreur]

    def post(self, request, pk):
        commande = _commande_de_la_ville(request.user, pk)
        commande = services.livrer(
            commande=commande, livreur=request.user, adresse_ip=adresse_ip(request)
        )
        return Response(commande_pour_livreur(commande, user=request.user))
