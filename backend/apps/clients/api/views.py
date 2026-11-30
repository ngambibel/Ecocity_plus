"""API du compte client (namespace /api/v1/moi/, §7).

Les vues ne portent pas de règle métier : validation d'entrée puis appel des services.
Le compte client est relié aux clients par son **téléphone** (pas de FK). Tout est **cadré
au compte** : un client ne voit et ne paie que ses propres domiciles.
"""

from __future__ import annotations

import datetime as dt

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from apps.clients.api.serializers import (
    collecte_resume,
    domicile_pour_renouvellement,
    domicile_resume,
    paiement_resume,
)
from apps.clients.services import domiciles_du_compte, resoudre_qr_pour_compte
from apps.comptes.models import valider_e164
from apps.comptes.permissions import EstAgent, EstClient
from apps.core.dates import aujourdhui
from apps.core.exceptions import ErreurIntrouvable, ErreurValidation
from apps.integrations import registry
from apps.paiements.models import Operateur, Paiement
from apps.paiements.services import initier_paiement_mobile
from apps.planification.models import CollectePlanifiee

DUREES = (1, 3, 6)


def _telephone_prouve(utilisateur) -> str:
    """Téléphone du compte s'il est vérifié ; sinon une valeur qui ne correspond à aucun client."""
    return utilisateur.telephone if utilisateur.telephone_verifie else "\x1fnon-verifie"


def _domicile_du_compte(utilisateur, pk):
    """Domicile du compte par id, ou `ErreurIntrouvable` (jamais celui d'un autre)."""
    domicile = domiciles_du_compte(utilisateur).filter(pk=pk).first()
    if domicile is None:
        raise ErreurIntrouvable("Domicile introuvable.")
    return domicile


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


class MesDomicilesView(APIView):
    """GET /api/v1/moi/domiciles/ — mes domiciles (statut + fin d'abonnement)."""

    permission_classes = [EstClient]

    def get(self, request):
        domiciles = domiciles_du_compte(request.user)
        return Response([domicile_resume(d) for d in domiciles])


class MonQrPdfView(APIView):
    """GET /api/v1/moi/domiciles/<id>/qr.pdf — fiche PDF du QR de mon domicile."""

    permission_classes = [EstClient]

    def get(self, request, pk):
        from django.http import HttpResponse

        from apps.clients.qrpdf import pdf_qr_domicile

        domicile = _domicile_du_compte(request.user, pk)
        pdf = pdf_qr_domicile(domicile)
        reponse = HttpResponse(pdf, content_type="application/pdf")
        reponse["Content-Disposition"] = f'attachment; filename="qr-ecocity-{domicile.pk}.pdf"'
        return reponse


class ProgrammeDomicileView(APIView):
    """GET /api/v1/moi/domiciles/<id>/programme/ — collectes à venir d'un domicile."""

    permission_classes = [EstClient]

    def get(self, request, pk):
        domicile = _domicile_du_compte(request.user, pk)
        depuis = aujourdhui() - dt.timedelta(days=7)
        collectes = (
            CollectePlanifiee.objects.filter(domicile=domicile, date_effective__gte=depuis)
            .order_by("date_effective")[:30]
        )
        return Response({
            "domicile": domicile_resume(domicile),
            "collectes": [collecte_resume(c) for c in collectes],
        })


class HistoriquePaiementsView(APIView):
    """GET /api/v1/moi/paiements/ — historique des paiements du compte."""

    permission_classes = [EstClient]

    def get(self, request):
        paiements = (
            Paiement.objects.filter(client__telephone=_telephone_prouve(request.user))
            .order_by("-cree_le")[:100]
        )
        return Response([paiement_resume(p) for p in paiements])


class StatutPaiementView(APIView):
    """GET /api/v1/moi/paiements/<reference>/ — statut d'un paiement (écran d'attente)."""

    permission_classes = [EstClient]

    def get(self, request, reference):
        paiement = Paiement.objects.filter(
            reference_interne=reference, client__telephone=_telephone_prouve(request.user)
        ).select_related("abonnement").first()
        if paiement is None:
            raise ErreurIntrouvable("Paiement introuvable.")
        data = paiement_resume(paiement)
        data["abonnement_fin"] = paiement.abonnement.fin.isoformat() if paiement.abonnement else None
        return Response(data)


class AgentEnrolerView(APIView):
    """POST /api/v1/agent/enroler/ — l'agent enrôle un domicile sur place (GPS < 15 m + QR)."""

    permission_classes = [EstAgent]

    def post(self, request):
        from django.contrib.gis.geos import Point

        from apps.clients.services import assurer_qr, enroler_domicile

        d = request.data
        nom = (d.get("nom") or "").strip()
        telephone = (d.get("telephone") or "").strip()
        if not nom or not telephone:
            raise ErreurValidation("Nom et téléphone requis.")
        try:
            lat, lng = float(d["lat"]), float(d["lng"])
            precision = float(d.get("precision"))
        except (KeyError, TypeError, ValueError) as exc:
            raise ErreurValidation("Position GPS (lat, lng, precision) requise.") from exc

        montant = d.get("montant_mensuel")
        paye = bool(d.get("paye_a_lavance"))
        try:
            duree = int(d.get("duree_mois") or 1)
        except (TypeError, ValueError):
            duree = 1

        # L'enrôlement propose le tarif et, si « payé à l'avance », encaisse l'abonnement et
        # accorde la livraison de gaz offerte — toute la règle est dans le service.
        domicile = enroler_domicile(
            nom=nom, telephone=telephone, email=(d.get("email") or ""),
            position=Point(lng, lat), precision_gps=precision,
            repere=(d.get("repere") or ""), nb_personnes=int(d.get("nb_personnes") or 1),
            volume=(d.get("volume") or "moyen"), agent=request.user,
            montant_mensuel=int(montant) if montant else None,
            paye_a_lavance=paye, duree_mois=duree,
        )
        qr = assurer_qr(domicile)  # idempotent : enroler_domicile en a déjà posé un
        return Response(
            {
                "domicile_id": str(domicile.pk),
                "client": domicile.client.nom,
                "zone": domicile.zone.code if domicile.zone_id else None,
                "hors_zone": domicile.zone_id is None,
                "qr_jeton": qr.jeton,
                # Lien de la fiche PDF du QR (même rendu que le dashboard), à télécharger sur place.
                "qr_pdf": f"/api/v1/agent/domiciles/{domicile.pk}/qr.pdf",
                "statut": domicile.statut,
                "paye_a_lavance": bool(domicile.livraison_gaz_offerte),
                "livraison_gaz_offerte": bool(domicile.livraison_gaz_offerte),
            },
            status=201,
        )


class AgentQrPdfView(APIView):
    """GET /api/v1/agent/domiciles/<id>/qr.pdf — fiche PDF du QR d'un domicile enrôlé.

    Rendu **identique** à celui du dashboard (`clients.qrpdf.pdf_qr_domicile`). Réservé à
    l'agent et cloisonné à sa ville : il ne télécharge que les QR des domiciles de sa ville.
    """

    permission_classes = [EstAgent]

    def get(self, request, pk):
        from django.http import HttpResponse
        from django.shortcuts import get_object_or_404

        from apps.clients.models import Domicile
        from apps.clients.qrpdf import pdf_qr_domicile
        from apps.comptes.acces import assert_meme_ville

        domicile = get_object_or_404(Domicile.objects.select_related("client", "zone"), pk=pk)
        assert_meme_ville(request.user, domicile, chemin="client.ville")
        pdf = pdf_qr_domicile(domicile)
        reponse = HttpResponse(pdf, content_type="application/pdf")
        reponse["Content-Disposition"] = f'attachment; filename="qr-ecocity-{domicile.pk}.pdf"'
        return reponse


class ReclamationsView(APIView):
    """GET/POST /api/v1/moi/reclamations/ — lister / ouvrir une réclamation (contestation)."""

    permission_classes = [EstClient]

    def get(self, request):
        from apps.reclamations.models import Reclamation

        reclamations = (
            Reclamation.objects.filter(client__telephone=_telephone_prouve(request.user))
            .select_related("collecte")
            .order_by("-cree_le")[:50]
        )
        return Response([
            {
                "id": str(r.pk),
                "collecte_date": r.collecte.date_effective.isoformat(),
                "motif": r.motif,
                "statut": r.statut,
                "echeance": r.echeance.isoformat(),
                "montant_avoir": r.montant_avoir,
            }
            for r in reclamations
        ])

    def post(self, request):
        from apps.reclamations.services import creer_reclamation

        collecte_id = request.data.get("collecte_id")
        motif = (request.data.get("motif") or "").strip()
        if not motif:
            raise ErreurValidation("Motif requis.")
        collecte = (
            CollectePlanifiee.objects.filter(pk=collecte_id)
            .filter(domicile__in=domiciles_du_compte(request.user))
            .select_related("domicile__client", "abonnement")
            .first()
        )
        if collecte is None:
            raise ErreurIntrouvable("Collecte introuvable.")
        reclamation = creer_reclamation(collecte=collecte, par=request.user, motif=motif)
        return Response({"id": str(reclamation.pk), "statut": reclamation.statut}, status=201)


class AbsencesView(APIView):
    """GET/POST /api/v1/moi/absences/ — signaler une absence (traitée ensuite par l'admin)."""

    permission_classes = [EstClient]

    def get(self, request):
        from apps.clients.models import Absence

        absences = (
            Absence.objects.filter(
                domicile__in=domiciles_du_compte(request.user), annulee=False
            )
            .select_related("domicile")
            .order_by("-debut")[:50]
        )
        return Response([
            {
                "id": str(a.pk),
                "domicile": a.domicile.repere,
                "debut": a.debut.isoformat(),
                "fin": a.fin.isoformat(),
                "motif": a.motif,
                "confirmee": a.confirmee,
            }
            for a in absences
        ])

    def post(self, request):
        from apps.clients.services import signaler_absence

        domicile = _domicile_du_compte(request.user, request.data.get("domicile_id"))
        try:
            debut = dt.date.fromisoformat(request.data.get("debut"))
            fin = dt.date.fromisoformat(request.data.get("fin"))
        except (TypeError, ValueError) as exc:
            raise ErreurValidation("Dates début/fin requises (AAAA-MM-JJ).") from exc
        absence = signaler_absence(
            domicile=domicile, debut=debut, fin=fin,
            motif=(request.data.get("motif") or "").strip(), par=request.user,
        )
        return Response({"id": str(absence.pk), "statut": "signalee"}, status=201)


class TelephoneView(APIView):
    """GET /api/v1/moi/telephone/ — le numéro du compte est-il vérifié ?"""

    permission_classes = [EstClient]

    def get(self, request):
        return Response({"verifie": request.user.telephone_verifie})


class TelephoneCodeView(APIView):
    """POST /api/v1/moi/telephone/code/ — envoie un code WhatsApp au numéro du compte."""

    permission_classes = [EstClient]

    def post(self, request):
        from apps.comptes.verification import envoyer_code

        envoyer_code(request.user)
        return Response({"envoye": True})


class TelephoneVerifierView(APIView):
    """POST /api/v1/moi/telephone/verifier/ — confirme le numéro avec le code reçu."""

    permission_classes = [EstClient]

    def post(self, request):
        from apps.comptes.verification import verifier_code

        verifier_code(request.user, str(request.data.get("code") or ""))
        return Response({"verifie": True})


class RenouvelerView(APIView):
    """POST /api/v1/moi/renouveler/ — initie un paiement Mobile Money pour un domicile.

    Entrée : `domicile_id`, `duree_mois` (1/3/6), `operateur` (mtn/orange). Le montant est
    **calculé serveur** (jamais fourni par le client). Ne souscrit qu'au crédit (webhook).
    """

    permission_classes = [EstClient]

    def post(self, request):
        domicile = _domicile_du_compte(request.user, request.data.get("domicile_id"))
        try:
            duree = int(request.data.get("duree_mois") or 0)
        except (TypeError, ValueError):
            duree = 0
        if duree not in DUREES:
            raise ErreurValidation("Durée invalide (1, 3 ou 6 mois).")
        operateur = request.data.get("operateur")
        if operateur not in Operateur.values:
            raise ErreurValidation("Opérateur invalide (mtn ou orange).")

        # Numéro à débiter : saisi par le client (il peut payer avec un autre numéro que
        # celui de son compte) ; à défaut, le numéro du compte. Validé au format E.164.
        payeur = (request.data.get("payeur") or "").strip() or request.user.telephone
        try:
            valider_e164(payeur)
        except DjangoValidationError as exc:
            raise ErreurValidation(
                "Numéro de paiement invalide (format international, ex. +2376XXXXXXXX)."
            ) from exc

        origine = request.data.get("origine") or "bouton"
        paiement, _resultat = initier_paiement_mobile(
            domicile=domicile, duree_mois=duree, payeur=payeur,
            operateur=operateur, origine=origine if origine in {"bouton", "scan_qr"} else "bouton",
        )
        return Response(
            {
                "reference": paiement.reference_interne,
                "statut": paiement.statut,
                "montant": paiement.montant,
                "lien": registry.passerelle("paiement").lien_paiement(reference=paiement.reference_interne),
            },
            status=201,
        )


class _InscriptionThrottle(AnonRateThrottle):
    """Anti-abus de l'auto-inscription publique : ~5 tentatives/min par IP."""

    scope = "inscription"

    def get_rate(self):
        return "5/min"


class InscriptionView(APIView):
    """POST /api/v1/moi/inscription/ — auto-inscription publique d'un client (app mobile).

    Crée le compte client + un domicile prospect et notifie les administrateurs. Accessible
    sans authentification (le futur client n'a pas encore de compte) mais throttlé.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []
    throttle_classes = [_InscriptionThrottle]

    def post(self, request):
        from django.contrib.gis.geos import Point

        from apps.clients.services import inscrire_compte_client

        d = request.data
        nom = (d.get("nom") or "").strip()
        telephone = (d.get("telephone") or "").strip()
        mot_de_passe = d.get("mot_de_passe") or ""
        if not nom or not telephone or not mot_de_passe:
            raise ErreurValidation("Nom, téléphone et mot de passe requis.")
        try:
            lat, lng = float(d["lat"]), float(d["lng"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ErreurValidation("Position (lat, lng) requise — place l'épingle sur la carte.") from exc

        _utilisateur, domicile = inscrire_compte_client(
            nom=nom, telephone=telephone, mot_de_passe=mot_de_passe,
            position=Point(lng, lat), email=(d.get("email") or ""),
            repere=(d.get("repere") or ""), nb_personnes=int(d.get("nb_personnes") or 1),
            volume=(d.get("volume") or "moyen"),
        )
        return Response(
            {
                "domicile_id": str(domicile.pk),
                "zone": domicile.zone.code if domicile.zone_id else None,
                "hors_zone": domicile.zone_id is None,
                "statut": domicile.statut,
            },
            status=201,
        )
