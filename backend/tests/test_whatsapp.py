"""Adaptateur WhatsApp Cloud API et garde-fous d'envoi."""

import json

import httpx
import pytest
from django.core.cache import cache

from apps.comptes import verification
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit
from apps.integrations.adaptateurs.whatsapp import AdaptateurWhatsApp
from apps.integrations.simulateurs import SimulateurCode


@pytest.fixture(autouse=True)
def _config(settings):
    cache.clear()
    settings.WHATSAPP_TOKEN, settings.WHATSAPP_PHONE_NUMBER_ID = "jeton", "42"


def _envoyer(h):
    return AdaptateurWhatsApp(httpx.MockTransport(h)).envoyer_code(destinataire="+237655000111", code="493817")


def test_message_conforme_au_modele_authentication():
    vu = {}

    def h(req):
        vu.update(url=str(req.url), auth=req.headers["Authorization"], corps=json.loads(req.content))
        return httpx.Response(200, json={"messages": [{"id": "wamid.1"}]})

    r = _envoyer(h)
    assert r.accepte and r.identifiant_externe == "wamid.1"
    assert vu["url"] == "https://graph.facebook.com/v26.0/42/messages" and vu["auth"] == "Bearer jeton"
    c = vu["corps"]
    assert c["to"] == "237655000111" and c["template"]["language"] == {"code": "fr"}
    corps, bouton = c["template"]["components"]
    assert corps["parameters"] == bouton["parameters"] == [{"type": "text", "text": "493817"}]
    assert (bouton["sub_type"], bouton["index"]) == ("url", "0")


@pytest.mark.parametrize("reponse", [
    httpx.Response(401, json={"error": {"code": 190, "message": "expired"}}),
    httpx.Response(500, text="x"), httpx.Response(200, json={}), httpx.Response(200, json=[])])
def test_echec_jamais_accepte_et_code_jamais_journalise(reponse, caplog):
    r = _envoyer(lambda req: reponse)
    assert not r.accepte and "493817" not in caplog.text + r.erreur and "jeton" not in caplog.text


def test_delai_depasse():
    def h(req):
        raise httpx.ReadTimeout("t")

    assert not _envoyer(h).accepte


def test_non_configure_refuse_sans_appel(settings):
    settings.WHATSAPP_TOKEN = ""
    assert not _envoyer(lambda req: pytest.fail("appel réseau")).accepte


def _compte(n):
    return Utilisateur.objects.create_user(telephone=f"+23765500011{n}", role=Role.CLIENT, telephone_verifie=False)


@pytest.mark.django_db
def test_limites_par_compte_et_globale(settings):
    u = _compte(1)
    for _ in range(3):
        verification.envoyer_code(u)
    with pytest.raises(ErreurConflit):
        verification.envoyer_code(u)
    settings.CODES_MAX_JOUR = 3
    with pytest.raises(ErreurConflit):
        verification.envoyer_code(_compte(2))


@pytest.mark.django_db
def test_echec_denvoi_annule_le_code(monkeypatch):
    u = _compte(1)
    monkeypatch.setattr(SimulateurCode, "envoyer_code", lambda s, **k: type("R", (), {"accepte": False})())
    with pytest.raises(ErreurConflit):
        verification.envoyer_code(u)
    assert cache.get(f"verif-tel:{u.pk}:code") is None
