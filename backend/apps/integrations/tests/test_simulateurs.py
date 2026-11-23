"""Tests des ports d'intégration via les simulateurs et le registre."""

import pytest

from apps.integrations.ports import StatutPaiement
from apps.integrations.registry import NOMS_CONNUS, passerelle, reinitialiser_cache
from apps.integrations.simulateurs import (
    ItinerairePlusProcheVoisin,
    SimulateurCode,
    SimulateurPaiement,
    SimulateurPush,
)


def test_registre_fournit_les_simulateurs_par_defaut():
    reinitialiser_cache()
    assert isinstance(passerelle("paiement"), SimulateurPaiement)
    assert isinstance(passerelle("push"), SimulateurPush)
    assert isinstance(passerelle("code"), SimulateurCode)
    assert NOMS_CONNUS == {"paiement", "sms", "code", "email", "push", "itineraire"}


def test_registre_refuse_un_nom_inconnu():
    with pytest.raises(ValueError):
        passerelle("telepathie")


def test_simulateur_paiement_confirmable():
    sim = SimulateurPaiement()
    r = sim.collecter(reference="PAY-1", telephone="+237690000000", montant=3000, description="x")
    assert r.statut == StatutPaiement.EN_ATTENTE
    # Avant confirmation, le statut reste en attente.
    assert sim.statut(reference=r.reference_externe).statut == StatutPaiement.EN_ATTENTE
    # Après confirmation (équivalent d'un paiement validé), il passe réussi.
    SimulateurPaiement.confirmer(r.reference_externe)
    releve = sim.statut(reference=r.reference_externe)
    assert releve.statut == StatutPaiement.REUSSI
    assert releve.montant == 3000
    assert releve.reference == "PAY-1"


def test_paiement_montant_positif_en_attente():
    res = SimulateurPaiement().collecter(
        reference="AB-1", telephone="+237655000000", montant=3000, description="Abonnement"
    )
    assert res.statut is StatutPaiement.EN_ATTENTE
    assert res.montant == 3000
    assert res.reference_externe.startswith("SIM-")


def test_paiement_montant_nul_echoue():
    res = SimulateurPaiement().collecter(
        reference="AB-2", telephone="+237655000000", montant=0, description="x"
    )
    assert res.statut is StatutPaiement.ECHEC


def test_push_sans_jeton_refuse():
    res = SimulateurPush().envoyer(jeton_fcm="", titre="t", corps="c")
    assert res.accepte is False


def test_itineraire_plus_proche_voisin():
    depot = (0.0, 0.0)
    arrets = [(10.0, 0.0), (1.0, 0.0), (5.0, 0.0)]
    ordre = ItinerairePlusProcheVoisin().ordonner(depart=depot, arrets=arrets)
    assert ordre == [1, 2, 0]  # 1 (le plus proche), puis 5, puis 10
