"""Tests du service notifier : choix des canaux, rendu, suivi des statuts."""

import pytest

from apps.comptes.models import Plateforme, Role, Utilisateur
from apps.comptes.services import enregistrer_appareil
from apps.core.exceptions import ErreurValidation
from apps.notifications.models import Canal, Evenement, Message, ModeleMessage, Statut
from apps.notifications.services import notifier

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_avec_contacts():
    u = Utilisateur.objects.create_user(
        telephone="+237655777888", email="awa@example.cm", role=Role.CLIENT, nom="Awa"
    )
    enregistrer_appareil(u, identifiant_appareil="tel-A", plateforme=Plateforme.ANDROID, jeton_fcm="fcm-xyz")
    return u


@pytest.fixture
def gabarits_paiement():
    ModeleMessage.objects.create(
        evenement=Evenement.PAIEMENT_CONFIRME, canal=Canal.PUSH,
        sujet="Paiement reçu", corps="Bonjour {nom}, {montant} FCFA reçus.",
    )
    ModeleMessage.objects.create(
        evenement=Evenement.PAIEMENT_CONFIRME, canal=Canal.EMAIL,
        sujet="Reçu EcoCity", corps="Merci {nom}.",
    )


def test_notifier_envoie_push_et_email_par_defaut(client_avec_contacts, gabarits_paiement):
    msgs = notifier(
        client_avec_contacts, Evenement.PAIEMENT_CONFIRME, {"nom": "Awa", "montant": "3 000"}
    )
    canaux = {m.canal for m in msgs}
    assert canaux == {Canal.PUSH, Canal.EMAIL}
    assert all(m.statut == Statut.ENVOYE for m in msgs)
    push = next(m for m in msgs if m.canal == Canal.PUSH)
    assert push.corps == "Bonjour Awa, 3 000 FCFA reçus."
    assert push.identifiant_fournisseur
    assert push.tentatives == 1


def test_canal_sans_gabarit_est_ignore(client_avec_contacts):
    ModeleMessage.objects.create(
        evenement=Evenement.PASSAGE_EFFECTUE, canal=Canal.PUSH, corps="Passage effectué.",
    )
    msgs = notifier(client_avec_contacts, Evenement.PASSAGE_EFFECTUE)
    assert [m.canal for m in msgs] == [Canal.PUSH]  # pas d'e-mail (aucun gabarit)


def test_email_ignore_si_adresse_absente(gabarits_paiement):
    sans_email = Utilisateur.objects.create_user(telephone="+237655777999", role=Role.CLIENT, nom="Ndi")
    msgs = notifier(sans_email, Evenement.PAIEMENT_CONFIRME, {"nom": "Ndi", "montant": "0"})
    # ni push (aucun appareil), ni e-mail (adresse vide) -> rien
    assert msgs == []


def test_variable_manquante_leve_erreur(client_avec_contacts):
    ModeleMessage.objects.create(
        evenement=Evenement.ABONNEMENT_SUSPENDU, canal=Canal.EMAIL,
        sujet="Suspension", corps="Bonjour {nom}, solde {montant}.",
    )
    with pytest.raises(ErreurValidation):
        notifier(client_avec_contacts, Evenement.ABONNEMENT_SUSPENDU, {"nom": "Awa"})


def test_sms_uniquement_si_demande(client_avec_contacts):
    ModeleMessage.objects.create(
        evenement=Evenement.ABONNEMENT_SUSPENDU, canal=Canal.SMS, corps="Abonnement suspendu.",
    )
    msgs = notifier(
        client_avec_contacts, Evenement.ABONNEMENT_SUSPENDU, canaux=[Canal.SMS]
    )
    assert [m.canal for m in msgs] == [Canal.SMS]
    assert Message.objects.filter(canal=Canal.SMS, statut=Statut.ENVOYE).count() == 1
