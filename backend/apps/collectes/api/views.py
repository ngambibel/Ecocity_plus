"""API terrain : collecteur (tournée, passages, incidents, service) et superviseur (décisions).

Les vues ne portent aucune règle métier : validation d'entrée (serializers) puis appel des
services ; les `ErreurMetier` sont traduites en `{code, message}` par le handler DRF.
"""

from __future__ import annotations

import datetime as dt

from django.contrib.gis.geos import Point
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.collectes.api.serializers import (
    CloturerIn,
    DeciderIn,
    IncidentIn,
    PriseServiceIn,
    TourneeSerializer,
    ValiderPassageIn,
)
from apps.collectes.models import DecisionAbsence, PriseService
from apps.collectes.photos import photo_stockee
from apps.collectes.services import (
    cloturer_service,
    decider_absence,
    declarer_incident,
    prendre_service,
    valider_par_qr,
    valider_passage,
)
from apps.comptes.acces import assert_meme_ville, restreindre
from apps.comptes.permissions import EstCollecteur, EstSuperviseur
from apps.core.dates import aujourdhui
from apps.planification.models import CollectePlanifiee, StatutCollecte, Tournee


def _appareil_actif(user):
    return user.appareils.filter(actif=True).first()


class MaTourneeView(APIView):
    """GET /api/v1/ma-tournee/?date=AAAA-MM-JJ — la tournée du jour du collecteur (sans montants)."""

    permission_classes = [EstCollecteur]

    def get(self, request):
        param = request.query_params.get("date")
        jour = dt.date.fromisoformat(param) if param else aujourdhui()
        tournees = list(
            Tournee.objects.filter(collecteur=request.user, date=jour).select_related("zone")
        )
        for t in tournees:
            t.collectes_ordonnees = list(
                t.collectes.filter(statut=StatutCollecte.PLANIFIEE)
                .select_related("domicile__client")
                .order_by("ordre")
            )
        return Response(TourneeSerializer(tournees, many=True).data)


class PassageView(APIView):
    """POST /api/v1/passages/ — valide une collecte (scan QR ou id de collecte)."""

    permission_classes = [EstCollecteur]

    def post(self, request):
        s = ValiderPassageIn(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        commun = dict(
            collecteur=request.user, identifiant=d["identifiant"],
            horodatage_appareil=d["horodatage"], position=Point(d["lng"], d["lat"]),
            precision_gps=d.get("precision"), appareil=_appareil_actif(request.user),
        )
        if d.get("jeton"):
            passage = valider_par_qr(d["jeton"], **commun)
        else:
            collecte = get_object_or_404(CollectePlanifiee, pk=d["collecte"])
            assert_meme_ville(request.user, collecte, chemin="domicile.client.ville")
            with photo_stockee(d.get("photo", ""), "passages") as depot:
                passage = valider_passage(collecte, methode=d["methode"], photo=depot.cle, **commun)
                depot.conserver_si(passage.photo)
        return Response(
            {"passage_id": str(passage.pk), "statut": passage.statut,
             "distance_m": round(passage.distance_domicile or 0, 1)},
            status=201,
        )


class IncidentView(APIView):
    """POST /api/v1/incidents/ — déclare un incident (photo obligatoire)."""

    permission_classes = [EstCollecteur]

    def post(self, request):
        s = IncidentIn(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        collecte = get_object_or_404(CollectePlanifiee, pk=d["collecte"])
        assert_meme_ville(request.user, collecte, chemin="domicile.client.ville")
        with photo_stockee(d["photo"], "incidents") as depot:
            passage, decision = declarer_incident(
                collecte, collecteur=request.user, identifiant=d["identifiant"],
                horodatage_appareil=d["horodatage"], position=Point(d["lng"], d["lat"]),
                statut=d["statut"], photo=depot.cle, precision_gps=d.get("precision"),
                appareil=_appareil_actif(request.user),
            )
            depot.conserver_si(passage.photo)
        return Response(
            {"passage_id": str(passage.pk), "statut": passage.statut,
             "decision_id": str(decision.pk) if decision else None},
            status=201,
        )


class PriseServiceView(APIView):
    """POST /api/v1/prise-service/ — prise de service (check-list bloquante)."""

    permission_classes = [EstCollecteur]

    def post(self, request):
        s = PriseServiceIn(data=request.data)
        s.is_valid(raise_exception=True)
        d = s.validated_data
        tournee = get_object_or_404(Tournee, pk=d["tournee"])
        assert_meme_ville(request.user, tournee, chemin="zone.ville")
        if tournee.collecteur_id != request.user.pk:
            raise Http404("Ressource introuvable.")  # tournée d'un autre collecteur
        with photo_stockee(d.get("photo_jauge", ""), "jauges") as depot:
            prise = prendre_service(
                tournee=tournee, collecteur=request.user, km_depart=d["km_depart"],
                checklist=d.get("checklist") or {}, photo_jauge=depot.cle,
            )
            depot.conserver_si(prise.photo_jauge)
        return Response({"prise_id": str(prise.pk)}, status=201)


class CloturerServiceView(APIView):
    """POST /api/v1/cloturer-service/ — clôture ; non visités -> manquée."""

    permission_classes = [EstCollecteur]

    def post(self, request):
        s = CloturerIn(data=request.data)
        s.is_valid(raise_exception=True)
        prise = get_object_or_404(
            PriseService, pk=s.validated_data["prise"], collecteur=request.user
        )
        n = cloturer_service(prise, km_arrivee=s.validated_data["km_arrivee"])
        return Response({"manquees": n})


class DecisionsAbsenceListView(APIView):
    """GET /api/v1/decisions-absence/ — file des décisions en attente (superviseur)."""

    permission_classes = [EstSuperviseur]

    def get(self, request):
        en_attente = restreindre(
            DecisionAbsence.objects.filter(decide_le__isnull=True)
            .select_related("passage__collecte__domicile__client"),
            request.user,
            chemin="passage__collecte__domicile__client__ville",
        )
        data = [
            {
                "decision_id": str(dec.pk),
                "client": dec.passage.collecte.domicile.client.nom,
                "repere": dec.passage.collecte.domicile.repere,
                "date": dec.passage.collecte.date_effective,
                "photo": dec.passage.photo,
            }
            for dec in en_attente
        ]
        return Response(data)


class DeciderAbsenceView(APIView):
    """POST /api/v1/decisions-absence/<id>/decider/ — tranche (superviseur)."""

    permission_classes = [EstSuperviseur]

    def post(self, request, pk):
        s = DeciderIn(data=request.data)
        s.is_valid(raise_exception=True)
        decision = get_object_or_404(DecisionAbsence, pk=pk)
        assert_meme_ville(
            request.user, decision, chemin="passage.collecte.domicile.client.ville"
        )
        decider_absence(decision, choix=s.validated_data["choix"], par=request.user,
                        commentaire=s.validated_data.get("commentaire", ""))
        return Response({"decision_id": str(decision.pk), "choix": decision.decision})
