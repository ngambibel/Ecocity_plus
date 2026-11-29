"""Tests de l'adaptateur CamPay (httpx mocké) et du garde-fou prod."""

import json

import httpx
import jwt
import pytest
from django.core.cache import cache
from django.test import override_settings

from apps.integrations.adaptateurs.campay import AdaptateurCamPay
from apps.integrations.checks import campay_pas_en_demo_en_prod
from apps.integrations.ports import StatutPaiement


def _handler(request: httpx.Request) -> httpx.Response:
    chemin = request.url.path
    if chemin.endswith("/token/"):
        return httpx.Response(200, json={"token": "jeton-test"})
    if chemin.endswith("/collect/"):
        corps = json.loads(request.content)
        return httpx.Response(200, json={
            "reference": "CP-123", "ussd_code": "*126#", "operator": "MTN",
            "external_reference": corps["external_reference"],
        })
    if "/transaction/" in chemin:
        return httpx.Response(200, json={
            "status": "SUCCESSFUL", "amount": "3000",
            "external_reference": "PAY-ABC", "reference": "CP-123", "operator": "MTN",
        })
    if chemin.endswith("/balance/"):
        return httpx.Response(200, json={
            "total_balance": 50000, "available_balance": 42000, "currency": "XAF",
        })
    if chemin.endswith("/withdraw/"):
        corps = json.loads(request.content)
        return httpx.Response(200, json={
            "reference": "CPW-999", "external_reference": corps["external_reference"],
        })
    return httpx.Response(404)


def _adaptateur():
    return AdaptateurCamPay(transport=httpx.MockTransport(_handler))


@pytest.fixture(autouse=True)
def _vide_cache():
    cache.delete("campay:token")
    yield


def test_collecter_renvoie_en_attente_avec_reference_fournisseur():
    r = _adaptateur().collecter(
        reference="PAY-ABC", telephone="+237690000000", montant=3000, description="Abo"
    )
    assert r.statut == StatutPaiement.EN_ATTENTE
    assert r.reference == "PAY-ABC"
    assert r.reference_externe == "CP-123"


def test_statut_mappe_successful_vers_reussi():
    r = _adaptateur().statut(reference="CP-123")
    assert r.statut == StatutPaiement.REUSSI
    assert r.montant == 3000
    assert r.reference == "PAY-ABC"  # external_reference


def test_solde_lit_le_solde_disponible():
    solde = _adaptateur().solde()
    assert solde.disponible == 42000  # available_balance privilégié
    assert solde.total == 50000
    assert solde.devise == "XAF"


def test_decaisser_renvoie_en_attente_avec_reference_fournisseur():
    r = _adaptateur().decaisser(
        reference="RET-ABC", telephone="+237690000000", montant=5000, description="Retrait"
    )
    assert r.statut == StatutPaiement.EN_ATTENTE
    assert r.reference == "RET-ABC"
    assert r.reference_externe == "CPW-999"


def test_decaisser_refuse_sur_4xx_franc():
    from apps.integrations.ports import PaiementRefuse

    def handler_refus(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/token/"):
            return httpx.Response(200, json={"token": "jeton-test"})
        return httpx.Response(400, json={"detail": "fonds insuffisants"})

    adaptateur = AdaptateurCamPay(transport=httpx.MockTransport(handler_refus))
    with pytest.raises(PaiementRefuse):
        adaptateur.decaisser(reference="RET-X", telephone="+237690000000", montant=5000, description="x")


@override_settings(CAMPAY_WEBHOOK_KEY="secret-webhook")
def test_verifier_webhook_accepte_signature_valide_rejette_sinon():
    adaptateur = _adaptateur()
    bon = jwt.encode({"reference": "CP-123"}, "secret-webhook", algorithm="HS256")
    corps = json.dumps({"reference": "CP-123", "status": "SUCCESSFUL", "signature": bon}).encode()
    assert adaptateur.verifier_webhook(corps=corps, entetes={}) is not None

    mauvais = jwt.encode({"reference": "CP-123"}, "autre-cle", algorithm="HS256")
    corps_ko = json.dumps({"reference": "CP-123", "signature": mauvais}).encode()
    assert adaptateur.verifier_webhook(corps=corps_ko, entetes={}) is None
    # Corps non signé : rejeté.
    assert adaptateur.verifier_webhook(corps=b'{"reference":"CP-123"}', entetes={}) is None


@override_settings(
    DEBUG=False,
    CAMPAY_BASE_URL="https://demo.campay.net/api",
    INTEGRATIONS={"paiement": "apps.integrations.adaptateurs.campay.AdaptateurCamPay"},
)
def test_garde_fou_refuse_campay_demo_en_prod():
    erreurs = campay_pas_en_demo_en_prod(None)
    assert any(e.id == "paiements.E001" for e in erreurs)


@override_settings(DEBUG=True, CAMPAY_BASE_URL="https://demo.campay.net/api")
def test_garde_fou_neutre_en_dev():
    assert campay_pas_en_demo_en_prod(None) == []
