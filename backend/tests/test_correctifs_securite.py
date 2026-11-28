"""Non-régression des correctifs de sécurité."""

import base64
import datetime as dt
import io

import httpx
import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.urls import reverse
from PIL import Image
from rest_framework.test import APIClient

from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import Passage, PriseService
from apps.comptes import verification
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit
from apps.integrations import registry
from apps.integrations.adaptateurs.campay import AdaptateurCamPay
from apps.integrations.ports import (
    PaiementIncertain,
    PaiementRefuse,
    ResultatPaiement,
    StatutPaiement,
)
from apps.integrations.simulateurs import SimulateurCode, SimulateurPaiement
from apps.paiements.models import EvenementWebhook, Paiement
from apps.paiements.services import initier_paiement_mobile, traiter_evenement
from apps.planification.models import StatutCollecte
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.models import Ville
from apps.zones.services import creer_zone, ville_par_defaut

pytestmark = pytest.mark.django_db
TEL = "+237655000111"


@pytest.fixture(autouse=True)
def _cadre(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    cache.clear()
    poly = MultiPolygon(Polygon([(9.70, 4.05), (9.71, 4.05), (9.71, 4.06), (9.70, 4.06), (9.70, 4.05)]))
    creer_zone(code="Z1", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)


@pytest.fixture
def dom():
    agent = Utilisateur.objects.create_user(telephone="+237600000009", role=Role.AGENT, ville=ville_par_defaut())
    d = enroler_domicile(nom="Awa", telephone=TEL, position=Point(9.705, 4.055), precision_gps=5.0)
    proposer_tarif(domicile=d, montant_mensuel=3000, auteur=agent, applicable_a_partir_du=dt.date(2026, 1, 1))
    return d


def _api(u):
    c = APIClient()
    c.force_authenticate(u)
    return c


def _inscrire(mdp="EcoCity2026"):
    return APIClient().post("/api/v1/moi/inscription/", {
        "nom": "Pirate", "telephone": TEL, "mot_de_passe": mdp, "lat": 4.055, "lng": 9.705}, format="json")


# 1 — vol de compte
def test_inscription_avec_le_numero_dautrui_ne_donne_rien(dom):
    assert _inscrire().status_code == 201
    u = Utilisateur.objects.get(telephone=TEL)
    assert u.telephone_verifie is False
    api = _api(u)
    assert api.get("/api/v1/moi/domiciles/").data == []
    assert api.get("/api/v1/moi/paiements/").data == []
    qr = attribuer_qr(dom)
    assert api.post("/api/v1/moi/qr/resoudre/", {"jeton": qr.jeton}, format="json").status_code == 404
    assert api.post("/api/v1/moi/renouveler/", {"domicile_id": str(dom.pk), "duree_mois": 1, "operateur": "mtn"},
                    format="json").status_code == 404


def test_code_whatsapp_ouvre_lacces(dom, monkeypatch):
    envoyes = []
    monkeypatch.setattr(SimulateurCode, "envoyer_code", lambda s, *, destinataire, code: (
        envoyes.append(code), type("R", (), {"accepte": True})())[1])
    _inscrire()
    u = Utilisateur.objects.get(telephone=TEL)
    api = _api(u)
    assert api.post("/api/v1/moi/telephone/code/").status_code == 200
    code = envoyes[0]
    faux = "000000" if code != "000000" else "111111"
    assert api.post("/api/v1/moi/telephone/verifier/", {"code": faux}, format="json").status_code == 400
    assert api.post("/api/v1/moi/telephone/verifier/", {"code": code}, format="json").status_code == 200
    u.refresh_from_db()
    assert u.telephone_verifie and len(_api(u).get("/api/v1/moi/domiciles/").data) >= 1


def test_code_bloque_apres_cinq_essais(dom):
    _inscrire()
    u = Utilisateur.objects.get(telephone=TEL)
    code = verification.generer_code_assiste(u)
    api = _api(u)
    faux = "000000" if code != "000000" else "111111"
    for _ in range(5):
        api.post("/api/v1/moi/telephone/verifier/", {"code": faux}, format="json")
    assert api.post("/api/v1/moi/telephone/verifier/", {"code": code}, format="json").status_code == 400


def test_titulaire_reprend_son_numero_et_revoque_le_pirate(dom):
    _inscrire("PirateEco2026")
    jeton = APIClient().post("/api/v1/auth/token/", {"telephone": TEL, "password": "PirateEco2026"}, format="json").data
    assert _inscrire("TitulaireEco2026").status_code == 201
    u = Utilisateur.objects.get(telephone=TEL)
    assert u.check_password("TitulaireEco2026")
    pirate = APIClient()
    pirate.credentials(HTTP_AUTHORIZATION=f"Bearer {jeton['access']}")
    assert pirate.get("/api/v1/moi/domiciles/").status_code == 401
    # Le rafraîchissement recopie l'empreinte de l'ancien mot de passe : l'accès obtenu est inutilisable.
    r = APIClient().post("/api/v1/auth/token/rafraichir/", {"refresh": jeton["refresh"]}, format="json")
    if r.status_code == 200:
        pirate.credentials(HTTP_AUTHORIZATION=f"Bearer {r.data['access']}")
        assert pirate.get("/api/v1/moi/domiciles/").status_code == 401
    u.telephone_verifie = True
    u.save()
    assert _inscrire("AutreEco2026").status_code == 400  # compte vérifié : intouchable


# 2 — photos
def _image(taille=(2400, 1800)):
    b = io.BytesIO()
    ex = Image.Exif()
    ex[0x010F] = "MARQUE-SECRETE"
    Image.new("RGB", taille, "green").save(b, "JPEG", exif=ex)
    return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()


@pytest.fixture
def terrain(dom):
    v = ville_par_defaut()
    col = Utilisateur.objects.create_user(telephone="+237600000010", role=Role.COLLECTEUR, ville=v)
    _a, cs = souscrire(domicile=dom, duree_mois=1, date_paiement=dt.date(2026, 1, 5))
    c = next(c for c in cs if c.statut == StatutCollecte.PLANIFIEE)
    c.tournee.collecteur = col
    c.tournee.save()
    return col, c, v


def _incident(col, c, photo, ident="i1"):
    return _api(col).post(reverse("collectes_api:incidents"), {
        "collecte": str(c.pk), "identifiant": ident, "horodatage": f"{c.date_effective}T08:00:00+01:00",
        "lat": 4.055, "lng": 9.705, "statut": "client_absent", "photo": photo}, format="json")


def test_photo_stockee_reencodee_et_rejeu_sans_orphelin(terrain, client):
    col, c, v = terrain
    assert _incident(col, c, _image()).status_code == 201
    p = Passage.objects.get()
    assert p.photo.startswith("photos/incidents/") and len(p.photo) < 255
    brut = default_storage.open(p.photo).read()
    assert b"MARQUE-SECRETE" not in brut and max(Image.open(io.BytesIO(brut)).size) == 1600
    assert _incident(col, c, _image()).status_code == 201
    dossier = p.photo.rsplit("/", 1)[0]
    assert len(default_storage.listdir(dossier)[1]) == 1
    url = reverse("collectes_web:passage-photo", args=[p.pk])
    sup = Utilisateur.objects.create_user(telephone="+237600000011", role=Role.SUPERVISEUR, ville=v)
    client.force_login(sup, backend="django.contrib.auth.backends.ModelBackend")
    assert client.get(url)["Content-Type"] == "image/jpeg"
    autre = Utilisateur.objects.create_user(telephone="+237600000012", role=Role.SUPERVISEUR,
                                            ville=Ville.objects.create(code="BBB", nom="B"))
    client.force_login(autre, backend="django.contrib.auth.backends.ModelBackend")
    assert client.get(url).status_code == 404


@pytest.mark.parametrize("photo", ["photos/incidents/2026/01/autre.jpg", "data:image/jpeg;base64,AAAA",
                                   "data:image/svg+xml;base64,PHN2Zy8+", "data:image/jpeg;base64,@@"])
def test_photo_invalide_refusee(terrain, photo):
    col, c, _ = terrain
    assert _incident(col, c, photo).status_code == 400
    assert Passage.objects.count() == 0


# 3 — clôture
def test_collecteur_ne_touche_pas_a_la_tournee_dun_autre(terrain):
    col, c, v = terrain
    autre = Utilisateur.objects.create_user(telephone="+237600000013", role=Role.COLLECTEUR, ville=v)
    corps = {"tournee": str(c.tournee.pk), "km_depart": 1}
    assert _api(autre).post(reverse("collectes_api:prise-service"), corps, format="json").status_code == 404
    assert _api(col).post(reverse("collectes_api:prise-service"), corps, format="json").status_code == 201
    fin = {"prise": str(PriseService.objects.get().pk), "km_arrivee": 5}
    assert _api(autre).post(reverse("collectes_api:cloturer-service"), fin, format="json").status_code == 404
    assert _api(col).post(reverse("collectes_api:cloturer-service"), fin, format="json").status_code == 200


# 4 — paiements
def _passerelle(monkeypatch, exc=None):
    monkeypatch.setattr(SimulateurPaiement, "collecter", lambda s, **k: (_ for _ in ()).throw(exc))
    registry.reinitialiser_cache()


def _payer(d):
    return initier_paiement_mobile(domicile=d, duree_mois=1, payeur=TEL, operateur="mtn")


def test_delai_depasse_garde_la_trace_et_webhook_credite(dom, monkeypatch):
    _passerelle(monkeypatch, PaiementIncertain("x"))
    p, _ = _payer(dom)
    assert Paiement.objects.get().statut == "en_attente" and p.reference == ""
    monkeypatch.setattr(SimulateurPaiement, "statut", lambda s, *, reference: ResultatPaiement(
        reference=p.reference_interne, statut=StatutPaiement.REUSSI, montant=p.montant))
    ev = EvenementWebhook.objects.create(identifiant="EXT1", payload={"reference": "EXT1"}, reference=p.reference_interne)
    assert traiter_evenement(ev) == "credite"


def test_webhook_visant_un_autre_paiement_ne_credite_pas(dom, monkeypatch):
    _passerelle(monkeypatch, PaiementIncertain("x"))
    p, _ = _payer(dom)
    monkeypatch.setattr(SimulateurPaiement, "statut", lambda s, *, reference: ResultatPaiement(
        reference="PAY-AUTRE", statut=StatutPaiement.REUSSI, montant=p.montant))
    ev = EvenementWebhook.objects.create(identifiant="EXT2", payload={"reference": "EXT2"}, reference=p.reference_interne)
    assert traiter_evenement(ev) == "sans_reference"
    assert Paiement.objects.get().statut == "en_attente"


def test_refus_certain_marque_echoue(dom, monkeypatch):
    _passerelle(monkeypatch, PaiementRefuse("x"))
    with pytest.raises(ErreurConflit):
        _payer(dom)
    assert Paiement.objects.get().statut == "echoue"


def test_second_paiement_simultane_refuse(dom):
    _payer(dom)
    with pytest.raises(ErreurConflit):
        _payer(dom)
    assert Paiement.objects.count() == 1


@pytest.mark.django_db(transaction=True)
def test_aucune_transaction_ouverte_pendant_lappel(dom, monkeypatch):
    from django.db import connection

    vu = []
    origine = SimulateurPaiement.collecter

    def espion(self, **k):
        vu.append(connection.in_atomic_block)
        return origine(self, **k)

    monkeypatch.setattr(SimulateurPaiement, "collecter", espion)
    _payer(dom)
    assert vu == [False]


@pytest.mark.parametrize("reponse,attendu", [
    (httpx.ReadTimeout("t"), PaiementIncertain), (httpx.ConnectError("c"), PaiementRefuse),
    (httpx.Response(500), PaiementIncertain), (httpx.Response(400), PaiementRefuse),
    (httpx.Response(200, json={}), PaiementIncertain)])
def test_campay_classe_les_erreurs(reponse, attendu):
    def h(req):
        if req.url.path.endswith("/token/"):
            return httpx.Response(200, json={"token": "t"})
        if isinstance(reponse, Exception):
            raise reponse
        return reponse

    with pytest.raises(attendu):
        AdaptateurCamPay(transport=httpx.MockTransport(h)).collecter(
            reference="R", telephone=TEL, montant=100, description="d")


# 5 — cloisonnement QR et 2FA
def test_superviseur_ne_desactive_pas_le_qr_dune_autre_ville(dom, client):
    qr = attribuer_qr(dom)
    sup = Utilisateur.objects.create_user(telephone="+237600000012", role=Role.SUPERVISEUR,
                                          ville=Ville.objects.create(code="BBB", nom="B"))
    client.force_login(sup, backend="django.contrib.auth.backends.ModelBackend")
    from apps.clients.views import qr_desactiver
    url = next(reverse(f"clients:{n}", args=[qr.pk]) for n in ("qr-desactiver", "qr_desactiver")
               if _existe(f"clients:{n}", qr.pk))
    assert qr_desactiver and client.post(url).status_code == 404
    qr.refresh_from_db()
    assert qr.statut == "attribue"


def _existe(nom, pk):
    from django.urls import NoReverseMatch
    try:
        reverse(nom, args=[pk])
        return True
    except NoReverseMatch:
        return False


def test_2fa_obligatoire(client, settings):
    from django_otp.oath import TOTP
    from django_otp.plugins.otp_totp.models import TOTPDevice

    settings.EXIGER_2FA = True
    u = Utilisateur.objects.create_superuser(telephone="+237600000001", password="EcoCity2026!")
    client.force_login(u, backend="django.contrib.auth.backends.ModelBackend")
    for url in ("/gestion/", "/admin/"):
        assert client.get(url).status_code == 302  # mot de passe seul : refusé
    client.logout()
    r = client.post("/gestion/connexion/", {"telephone": u.telephone, "password": "EcoCity2026!"})
    assert r["Location"] == "/gestion/connexion/code/"
    assert b"data:image/png" in client.get("/gestion/connexion/code/").content
    d = TOTPDevice.objects.get(user=u)
    assert client.post("/gestion/connexion/code/", {"code": "abc"}).status_code == 200
    assert client.get("/gestion/").status_code == 302
    t = TOTP(d.bin_key, d.step, d.t0, d.digits)
    t.time = __import__("time").time()
    assert client.post("/gestion/connexion/code/", {"code": f"{t.token():06d}"}).status_code == 302
    assert client.get("/gestion/").status_code == 200 and client.get("/admin/").status_code == 200
    # Connexion suivante : le secret n'est plus jamais affiché.
    client.logout()
    client.post("/gestion/connexion/", {"telephone": u.telephone, "password": "EcoCity2026!"})
    assert b"data:image/png" not in client.get("/gestion/connexion/code/").content
