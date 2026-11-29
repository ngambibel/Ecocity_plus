"""Tests de la livraison de gaz : règle 1re/suivante, cycle de livraison, stock, cloisonnement.

Invariant **monétaire** vérifié : créditer un paiement de nature « gaz » ne crée **aucun**
abonnement de collecte (la souscription reste réservée à la nature « abonnement »).
"""

import datetime as dt

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon

from apps.abonnements.models import Abonnement
from apps.clients.services import enroler_domicile
from apps.comptes.models import Role, Utilisateur
from apps.core.exceptions import ErreurConflit, ErreurMetier
from apps.gaz import selectors, services
from apps.gaz.models import (
    CommandeGaz,
    DepotPartenaire,
    FormatBouteille,
    Reglement,
    StatutCommande,
    StockBouteille,
    TypeMouvement,
)
from apps.paiements.models import MoyenPaiement, NaturePaiement, Operateur, StatutPaiement
from apps.paiements.services import crediter_paiement
from apps.planification.services import souscrire
from apps.tarification.services import proposer_tarif
from apps.zones.services import creer_zone

pytestmark = pytest.mark.django_db

TEL = "+237655000222"


def _zone(tarif=3000):
    from apps.zones.models import Zone

    if not Zone.objects.filter(code="ZG").exists():
        poly = MultiPolygon(Polygon([(9.70, 4.05), (9.72, 4.05), (9.72, 4.07), (9.70, 4.07), (9.70, 4.05)]))
        creer_zone(code="ZG", nom="Akwa", polygone=poly, jours=[0, 3], prix_plancher=tarif)


def _compte_client_avec_abonnement(tel=TEL, tarif=3000):
    """Crée un compte client (tél vérifié), un domicile et un abonnement de collecte actif."""
    _zone(tarif)
    agent = Utilisateur.objects.create_user(telephone="+237699000001", role=Role.AGENT)
    domicile = enroler_domicile(
        nom="Awa", telephone=tel, position=Point(9.705, 4.055), precision_gps=5.0, agent=agent,
    )
    proposer_tarif(
        domicile=domicile, montant_mensuel=tarif, auteur=agent,
        applicable_a_partir_du=dt.date(2026, 1, 1),
    )
    souscrire(domicile=domicile)  # abonnement actif couvrant aujourd'hui
    compte = Utilisateur.objects.create_user(
        telephone=tel, role=Role.CLIENT, telephone_verifie=True,
    )
    return compte, domicile


def _depot_avec_stock(ville, *, format=FormatBouteille.KG12, quantite=10, prix=6500):
    depot = DepotPartenaire.objects.create(
        ville=ville, nom="Dépôt Tradex", position=Point(9.706, 4.056),
    )
    StockBouteille.objects.create(depot=depot, format=format, quantite=quantite, prix_unitaire=prix)
    return depot


# --- Règle 1re commande / suivantes ------------------------------------------
def test_sans_abonnement_actif_refuse():
    _zone()
    agent = Utilisateur.objects.create_user(telephone="+237699000002", role=Role.AGENT)
    domicile = enroler_domicile(
        nom="Sans abo", telephone="+237655000333", position=Point(9.705, 4.055),
        precision_gps=5.0, agent=agent,
    )
    compte = Utilisateur.objects.create_user(
        telephone="+237655000333", role=Role.CLIENT, telephone_verifie=True,
    )
    _depot_avec_stock(domicile.client.ville)
    with pytest.raises(ErreurMetier):
        services.creer_commande(
            utilisateur_client=compte, domicile_id=domicile.pk, format=FormatBouteille.KG12,
        )


def test_premiere_commande_est_prepayee_mobile_money():
    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville, prix=6500)

    commande, paiement, resultat = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    assert commande.reglement == Reglement.PREPAYE_MM
    assert commande.statut == StatutCommande.EN_ATTENTE_PAIEMENT
    assert commande.montant == 6500
    assert paiement is not None
    assert paiement.moyen == MoyenPaiement.MOBILE_MONEY
    assert paiement.nature == NaturePaiement.GAZ
    assert paiement.reference_interne.startswith("GAZ-")
    assert commande.paiement_id == paiement.pk


def test_credit_gaz_ne_cree_aucun_abonnement_et_met_a_livrer():
    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville)
    avant = Abonnement.objects.filter(domicile=domicile).count()

    commande, paiement, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    abo, cree = crediter_paiement(paiement, montant_confirme=paiement.montant)

    assert cree is True
    assert abo is None  # nature gaz : pas d'abonnement
    assert Abonnement.objects.filter(domicile=domicile).count() == avant  # inchangé
    commande.refresh_from_db()
    assert commande.statut == StatutCommande.A_LIVRER
    paiement.refresh_from_db()
    assert paiement.statut == StatutPaiement.CONFIRME


def test_deuxieme_commande_meme_periode_est_a_la_livraison():
    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville)
    # 1re commande (prépayée) crée une commande non annulée → consomme la "première".
    services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    commande2, paiement2, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk, format=FormatBouteille.KG12,
    )
    assert commande2.reglement == Reglement.A_LA_LIVRAISON
    assert commande2.statut == StatutCommande.A_LIVRER
    assert paiement2 is None


# --- Cycle de livraison & stock ----------------------------------------------
def test_livraison_especes_decremente_stock_et_cree_recu():
    compte, domicile = _compte_client_avec_abonnement()
    depot = _depot_avec_stock(domicile.client.ville, quantite=5, prix=6500)
    livreur = Utilisateur.objects.create_user(
        telephone="+237688000001", role=Role.LIVREUR, ville=domicile.client.ville,
        telephone_verifie=True,
    )
    # 1re commande consommée → la 2e est à la livraison (espèces).
    services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    commande, _, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk, format=FormatBouteille.KG12,
    )

    services.prendre(commande=commande, livreur=livreur)
    services.enlever_au_depot(commande=commande, livreur=livreur, depot_id=depot.pk)
    stock = StockBouteille.objects.get(depot=depot, format=FormatBouteille.KG12)
    assert stock.quantite == 4  # 5 - 1
    assert stock.mouvements.filter(type=TypeMouvement.SORTIE).count() == 1

    commande = services.livrer(commande=commande, livreur=livreur)
    assert commande.statut == StatutCommande.LIVREE
    assert commande.paiement is not None
    assert commande.paiement.moyen == MoyenPaiement.ESPECES
    assert commande.paiement.nature == NaturePaiement.GAZ
    assert commande.paiement.recu.startswith("GAZ-")


def test_enlevement_refuse_si_stock_insuffisant():
    compte, domicile = _compte_client_avec_abonnement()
    depot = _depot_avec_stock(domicile.client.ville, quantite=1)
    livreur = Utilisateur.objects.create_user(
        telephone="+237688000002", role=Role.LIVREUR, ville=domicile.client.ville,
        telephone_verifie=True,
    )
    commande, paiement, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    crediter_paiement(paiement, montant_confirme=paiement.montant)  # → à livrer
    commande.refresh_from_db()
    services.prendre(commande=commande, livreur=livreur)
    # La dernière bouteille est partie entre la commande et l'enlèvement (autre livreur).
    stock = StockBouteille.objects.get(depot=depot, format=FormatBouteille.KG12)
    services.ajuster_inventaire(stock=stock, nouvelle_quantite=0)
    with pytest.raises(ErreurConflit):
        services.enlever_au_depot(commande=commande, livreur=livreur, depot_id=depot.pk)


def test_prise_reservee_a_un_seul_livreur():
    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville)
    v = domicile.client.ville
    l1 = Utilisateur.objects.create_user(telephone="+237688000003", role=Role.LIVREUR, ville=v, telephone_verifie=True)
    l2 = Utilisateur.objects.create_user(telephone="+237688000004", role=Role.LIVREUR, ville=v, telephone_verifie=True)
    commande, paiement, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    crediter_paiement(paiement, montant_confirme=paiement.montant)
    commande.refresh_from_db()
    services.prendre(commande=commande, livreur=l1)
    with pytest.raises(ErreurConflit):
        services.prendre(commande=commande, livreur=l2)


def test_annulation_restitue_le_stock():
    compte, domicile = _compte_client_avec_abonnement()
    depot = _depot_avec_stock(domicile.client.ville, quantite=5)
    livreur = Utilisateur.objects.create_user(
        telephone="+237688000005", role=Role.LIVREUR, ville=domicile.client.ville, telephone_verifie=True,
    )
    commande, paiement, _ = services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    crediter_paiement(paiement, montant_confirme=paiement.montant)
    commande.refresh_from_db()
    services.prendre(commande=commande, livreur=livreur)
    services.enlever_au_depot(commande=commande, livreur=livreur, depot_id=depot.pk)
    assert StockBouteille.objects.get(depot=depot, format=FormatBouteille.KG12).quantite == 4

    services.annuler(commande=commande, par=livreur)
    assert StockBouteille.objects.get(depot=depot, format=FormatBouteille.KG12).quantite == 5  # restitué


# --- Cloisonnement ville & stock management ----------------------------------
def test_commandes_livreur_cloisonnees_par_ville():
    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville)
    services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )  # 1re = prépayée en_attente
    # Rendre une commande "à livrer" :
    commande = CommandeGaz.objects.first()
    CommandeGaz.objects.filter(pk=commande.pk).update(statut=StatutCommande.A_LIVRER)

    from apps.zones.models import Ville

    autre_ville = Ville.objects.create(code="AUT", nom="Autre")
    livreur_autre = Utilisateur.objects.create_user(
        telephone="+237688000006", role=Role.LIVREUR, ville=autre_ville, telephone_verifie=True,
    )
    assert selectors.commandes_du_livreur(livreur_autre) == []  # ne voit rien hors sa ville


def test_entree_et_inventaire_tracent_les_mouvements():
    _zone()
    agent = Utilisateur.objects.create_user(telephone="+237699000009", role=Role.AGENT)
    domicile = enroler_domicile(
        nom="X", telephone="+237655000999", position=Point(9.705, 4.055), precision_gps=5.0, agent=agent,
    )
    depot = _depot_avec_stock(domicile.client.ville, quantite=2)
    stock = StockBouteille.objects.get(depot=depot, format=FormatBouteille.KG12)

    services.mouvement_entree(stock=stock, quantite=8, par=agent)
    stock.refresh_from_db()
    assert stock.quantite == 10
    services.ajuster_inventaire(stock=stock, nouvelle_quantite=7, par=agent)
    stock.refresh_from_db()
    assert stock.quantite == 7
    assert stock.mouvements.filter(type=TypeMouvement.ENTREE).count() == 1
    assert stock.mouvements.filter(type=TypeMouvement.INVENTAIRE).count() == 1


# --- Notifications de nouvelle commande (gérant + agent + livreur, même ville) ---
def _commande_a_livrer(domicile, depot):
    abo = Abonnement.objects.filter(domicile=domicile).first()
    return CommandeGaz.objects.create(
        client=domicile.client, domicile=domicile, abonnement=abo,
        format=FormatBouteille.KG12, quantite=1, prix_unitaire=6500, montant=6500,
        reglement=Reglement.A_LA_LIVRAISON, depot=depot, statut=StatutCommande.A_LIVRER,
    )


def test_notifier_nouvelle_commande_previent_le_personnel_de_la_ville():
    from apps.comptes.models import Appareil, Plateforme
    from apps.gaz.notifications import EVENEMENT, notifier_nouvelle_commande
    from apps.notifications.models import Canal, Message, NotificationInterne

    compte, domicile = _compte_client_avec_abonnement()
    ville = domicile.client.ville
    depot = _depot_avec_stock(ville)

    gerant = Utilisateur.objects.create_user(
        telephone="+237698000010", role=Role.SUPERVISEUR, ville=ville, email="g@ec.test",
    )
    agent = Utilisateur.objects.create_user(
        telephone="+237698000011", role=Role.AGENT, ville=ville,
    )
    Appareil.objects.create(
        utilisateur=agent, identifiant_appareil="a1", jeton_fcm="tok-agent",
        plateforme=Plateforme.WEB, actif=True,
    )
    livreur = Utilisateur.objects.create_user(
        telephone="+237698000012", role=Role.LIVREUR, ville=ville,
    )
    Appareil.objects.create(
        utilisateur=livreur, identifiant_appareil="l1", jeton_fcm="tok-livreur",
        plateforme=Plateforme.WEB, actif=True,
    )
    # Personnel d'une AUTRE ville : ne doit jamais être prévenu (cloisonnement).
    autre_ville = __import__("apps.zones.models", fromlist=["Ville"]).Ville.objects.create(
        code="ZZ", nom="Ailleurs",
    )
    gerant_autre = Utilisateur.objects.create_user(
        telephone="+237698000013", role=Role.SUPERVISEUR, ville=autre_ville, email="x@ec.test",
    )

    commande = _commande_a_livrer(domicile, depot)
    traites = notifier_nouvelle_commande(commande)

    assert traites == 3  # gérant + agent + livreur de la ville
    # Cloche back-office pour le gérant de la ville, pas pour celui d'ailleurs.
    assert NotificationInterne.objects.filter(destinataire=gerant, evenement=EVENEMENT).count() == 1
    assert not NotificationInterne.objects.filter(destinataire=gerant_autre).exists()
    # Push parti vers l'agent et le livreur (via simulateur) ; e-mail vers le gérant.
    assert Message.objects.filter(destinataire=agent, canal=Canal.PUSH).exists()
    assert Message.objects.filter(destinataire=livreur, canal=Canal.PUSH).exists()
    assert Message.objects.filter(destinataire=gerant, canal=Canal.EMAIL).exists()
    # Aucun message pour la ville voisine.
    assert not Message.objects.filter(destinataire=gerant_autre).exists()


def test_commande_especes_programme_la_notification_apres_commit(django_capture_on_commit_callbacks):
    """Une commande en espèces (réabonnement) planifie la notification de la ville après commit."""
    from unittest.mock import patch

    compte, domicile = _compte_client_avec_abonnement()
    _depot_avec_stock(domicile.client.ville)  # stock requis pour la 1re commande
    # 1re commande (prépayée) pour que la suivante soit « à la livraison ».
    services.creer_commande(
        utilisateur_client=compte, domicile_id=domicile.pk,
        format=FormatBouteille.KG12, operateur=Operateur.MTN,
    )
    with patch("apps.gaz.tasks.notifier_commande_gaz.delay") as delai:
        with django_capture_on_commit_callbacks(execute=True):
            services.creer_commande(
                utilisateur_client=compte, domicile_id=domicile.pk, format=FormatBouteille.KG12,
            )
    assert delai.called
