"""Tests des finances par ville et des retraits sécurisés (TOTP, blocage 3 échecs / 1 h).

Argent réel : on vérifie le plafond par **registre interne** (encaissé MM − retiré), la
protection par code Google Authenticator, le blocage après 3 échecs, et que le décaissement
passe par le port (simulateur en test) **sans** jamais dépasser le solde retirable.
"""

import time

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.cache import cache

from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurAutorisation, ErreurConflit, ErreurMetier
from apps.paiements import finances
from apps.paiements.models import (
    MoyenPaiement,
    Paiement,
    Retrait,
    StatutPaiement,
    StatutRetrait,
)
from apps.paiements.references import nouvelle_reference

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _cache_propre():
    cache.clear()
    yield
    cache.clear()


def _ville_et_client(code="ZF", tel="+237655700001"):
    from apps.zones.models import Zone

    if not Zone.objects.filter(code=code).exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.72, 4.05), (9.72, 4.07), (9.70, 4.07), (9.70, 4.05)]))
        from apps.zones.services import creer_zone

        creer_zone(code=code, nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=3000)
    agent = Utilisateur.objects.create_user(telephone="+237699700001", role=Role.AGENT)
    domicile = enroler_domicile(
        nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0, agent=agent,
    )
    return domicile.client.ville, domicile


def _encaisser_mm(domicile, montant, statut=StatutPaiement.CONFIRME):
    return Paiement.objects.create(
        client=domicile.client, domicile=domicile, montant=montant,
        moyen=MoyenPaiement.MOBILE_MONEY, statut=statut,
        reference_interne=nouvelle_reference("PAY"),
    )


def _gerant_2fa(ville, tel="+237698700001"):
    """Crée un gérant (superviseur) de la ville avec un appareil Google Authenticator confirmé."""
    from django_otp.plugins.otp_totp.models import TOTPDevice

    gerant = Utilisateur.objects.create_user(telephone=tel, role=Role.SUPERVISEUR, ville=ville)
    device = TOTPDevice.objects.create(user=gerant, name="g", confirmed=True)
    return gerant, device


def _code_totp(device) -> str:
    from django_otp.oath import TOTP

    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time.time()
    return format(totp.token(), f"0{device.digits}d")


# --- Registre interne --------------------------------------------------------
def test_solde_ville_encaisse_moins_retire():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 10000)
    _encaisser_mm(domicile, 5000, statut=StatutPaiement.EN_ATTENTE)  # non confirmé : ignoré
    Paiement.objects.create(  # espèces : hors CamPay, ignoré
        client=domicile.client, domicile=domicile, montant=9000,
        moyen=MoyenPaiement.ESPECES, statut=StatutPaiement.CONFIRME,
    )
    Retrait.objects.create(
        ville=ville, montant=3000, beneficiaire="+237650000000",
        statut=StatutRetrait.EN_ATTENTE, reference_interne=nouvelle_reference("RET"),
    )
    registre = finances.solde_ville(ville)
    assert registre == {"encaisse": 10000, "retire": 3000, "disponible": 7000}


def test_solde_campay_global_lit_le_fournisseur():
    solde = finances.solde_campay_global(force=True)
    assert solde is not None and solde.disponible > 0  # simulateur : solde large


# --- Retrait sécurisé --------------------------------------------------------
def test_retrait_reussi_reserve_le_montant():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 10000)
    gerant, device = _gerant_2fa(ville)

    retrait = finances.demander_retrait(
        gerant=gerant, montant=4000, beneficiaire="+237650000001", code_totp=_code_totp(device),
    )
    assert retrait.statut == StatutRetrait.EN_ATTENTE
    assert retrait.reference  # référence fournisseur (simulateur) enregistrée
    # Le montant est réservé : le disponible baisse.
    assert finances.solde_ville(ville)["disponible"] == 6000


def test_retrait_au_dessus_du_solde_refuse():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 3000)
    gerant, device = _gerant_2fa(ville)
    with pytest.raises(ErreurConflit):
        finances.demander_retrait(
            gerant=gerant, montant=5000, beneficiaire="+237650000002", code_totp=_code_totp(device),
        )
    assert not Retrait.objects.filter(ville=ville).exists()


def test_retrait_sans_2fa_refuse():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 10000)
    gerant = Utilisateur.objects.create_user(
        telephone="+237698700009", role=Role.SUPERVISEUR, ville=ville
    )
    with pytest.raises(ErreurMetier):
        finances.demander_retrait(
            gerant=gerant, montant=1000, beneficiaire="+237650000003", code_totp="000000",
        )


def test_retrait_role_non_autorise():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 10000)
    agent = Utilisateur.objects.create_user(
        telephone="+237698700010", role=Role.AGENT, ville=ville
    )
    with pytest.raises(ErreurAutorisation):
        finances.demander_retrait(
            gerant=agent, montant=1000, beneficiaire="+237650000004", code_totp="000000",
        )


def test_trois_echecs_bloquent_une_heure():
    ville, domicile = _ville_et_client()
    _encaisser_mm(domicile, 10000)
    gerant, device = _gerant_2fa(ville)

    for _ in range(3):
        with pytest.raises(ErreurAutorisation):
            finances.demander_retrait(
                gerant=gerant, montant=1000, beneficiaire="+237650000005", code_totp="000001",
            )
    # Bloqué ~1 h.
    reste = finances.secondes_avant_deverrouillage(gerant)
    assert 3500 < reste <= 3600
    # Même un code correct est refusé pendant le blocage.
    with pytest.raises(ErreurAutorisation):
        finances.demander_retrait(
            gerant=gerant, montant=1000, beneficiaire="+237650000005", code_totp=_code_totp(device),
        )
    assert not Retrait.objects.filter(ville=ville).exists()


# --- Visibilité du solde CamPay global (admin uniquement) --------------------
def test_solde_campay_global_visible_par_admin_seulement(client):
    from django.urls import reverse

    ville, _ = _ville_et_client(code="ZC", tel="+237655700300")
    gerant = Utilisateur.objects.create_user(
        telephone="+237698700020", role=Role.SUPERVISEUR, ville=ville
    )
    client.force_login(gerant)
    r = client.get(reverse("paiements_web:finances"))
    assert r.status_code == 200
    assert b"Solde CamPay" not in r.content  # le gérant ne voit pas le solde global

    admin = Utilisateur.objects.create_user(
        telephone="+237698700021", role=Role.ADMINISTRATEUR
    )
    client.force_login(admin)
    r = client.get(reverse("paiements_web:finances"))
    assert r.status_code == 200
    assert b"Solde CamPay" in r.content  # l'administrateur le voit


def test_bouton_retrait_visible_gerant_et_admin(client):
    from django.urls import reverse

    ville, _ = _ville_et_client(code="ZB", tel="+237655700400")
    gerant = Utilisateur.objects.create_user(
        telephone="+237698700030", role=Role.SUPERVISEUR, ville=ville
    )
    client.force_login(gerant)
    r = client.get(reverse("paiements_web:finances"))
    assert r.status_code == 200
    assert "Lancer le retrait" in r.content.decode()      # bouton présent pour le gérant
    assert 'name="ville"' not in r.content.decode()        # pas de sélecteur (ville implicite)

    admin = Utilisateur.objects.create_user(
        telephone="+237698700031", role=Role.ADMINISTRATEUR
    )
    client.force_login(admin)
    r = client.get(reverse("paiements_web:finances"))
    assert r.status_code == 200
    assert "Lancer le retrait" in r.content.decode()      # bouton AUSSI présent pour l'admin
    assert 'name="ville"' in r.content.decode()            # avec sélecteur de ville
