"""Données de démonstration du Référentiel (zones, clients, domiciles, QR, tarifs).

Usage :  python manage.py seed_demo [--force]
Idempotent : ne fait rien si des zones existent déjà (sauf --force qui repart de zéro).
Aucune donnée réelle, aucun argent réel : uniquement pour tester le rendu back-office.
"""

import datetime as dt

from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.abonnements.models import Abonnement
from apps.clients.models import Absence, Client, Domicile, QrCode, StatutCycleVie
from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import (
    DecisionAbsence,
    MethodePassage,
    Passage,
    PriseService,
    StatutPassage,
    VidageDecharge,
)
from apps.collectes.services import declarer_incident, prendre_service, valider_passage
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import FUSEAU_DOUALA, aujourdhui
from apps.planification.models import CollectePlanifiee, StatutCollecte, Tournee
from apps.planification.services import souscrire
from apps.tarification.models import FicheTarifaire, StatutFiche
from apps.tarification.services import proposer_tarif
from apps.zones.models import JourFerie, Ville, Zone
from apps.zones.services import creer_zone


def carre(x0, y0, cote):
    p = Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)])
    return MultiPolygon(p)


#: Deux villes autonomes pour illustrer le cloisonnement (Étape 10).
VILLES = [("DLA", "Douala"), ("YDE", "Yaoundé")]

#: Personnel de démo par ville (téléphone agent / collecteur). DLA conserve les identifiants
#: de démo historiques (collecteur +237600000002 / mot de passe « ecocity »).
STAFF = {
    "DLA": {"agent": "+237600000001", "collecteur": "+237600000002"},
    "YDE": {"agent": "+237600000003", "collecteur": "+237600000004"},
}

# (code, nom, coin bas-gauche, côté, jours, plancher, capacité, point intérieur, ville)
ZONES = [
    ("Z1", "Akwa", (9.70, 4.050), 0.020, [0, 3], 3000, 1, (9.705, 4.055), "DLA"),  # cap. volontairement basse (démo alerte capacité)
    ("Z2", "Bonanjo", (9.68, 4.030), 0.015, [1, 4], 3500, 100, (9.685, 4.037), "DLA"),
    ("Z3", "Deido", (9.73, 4.060), 0.015, [2, 5], 3000, 90, (9.735, 4.065), "YDE"),
    ("Z4", "Bonabéri", (9.66, 4.070), 0.015, [0, 3], 4000, 110, (9.667, 4.077), "YDE"),
]

# (nom, tel, zone_idx, statut, tarif, volume, nb_personnes, avec_qr)
CLIENTS = [
    ("Aïcha Moussa", "+237677214590", 0, StatutCycleVie.ACTIF, 5000, "moyen", 5, True),
    ("Jean Njoya", "+237690183302", 0, StatutCycleVie.ACTIF, 4000, "petit", 3, True),
    ("Rosine Kamga", "+237655401277", 2, StatutCycleVie.EN_GRACE, 2800, "moyen", 4, True),
    ("Restaurant Le Biniou", "+237699027118", 1, StatutCycleVie.ACTIF, 15000, "gros", 12, True),
    ("Thierry Etoundi", "+237674600931", 3, StatutCycleVie.ABSENT, 4500, "moyen", 4, True),
    ("Larissa Mbia", "+237652881406", 2, StatutCycleVie.SUSPENDU, 2900, "moyen", 3, True),
    ("Franck Ngando", "+237691472563", 2, StatutCycleVie.PROSPECT, 3500, "petit", 2, False),
    ("Kevin Owona", "+237658129720", 3, StatutCycleVie.RESILIE, 4000, "moyen", 3, False),
]


class Command(BaseCommand):
    help = "Crée des données de démonstration pour le back-office du Référentiel."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Efface puis recrée les données.")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["force"]:
            for modele in (DecisionAbsence, Passage, PriseService, VidageDecharge,
                           CollectePlanifiee, Tournee, Abonnement, Absence,
                           FicheTarifaire, QrCode, JourFerie, Domicile, Client, Zone):
                modele.objects.all().delete()
        if Zone.objects.exists():
            self.stdout.write(self.style.WARNING("Des zones existent déjà — rien à faire (--force pour recréer)."))
            return

        hier = aujourdhui() - dt.timedelta(days=1)
        debut_tarif = aujourdhui() - dt.timedelta(days=7)  # tarif déjà applicable

        admin = Utilisateur.objects.filter(telephone="+237600000000").first()
        if admin is None:
            admin = Utilisateur.objects.create_superuser(
                telephone="+237600000000", password="ecocity", nom="Admin Démo"
            )

        # Deux villes + un agent et un collecteur par ville (cloisonnement, Étape 10).
        villes = {code: Ville.objects.get_or_create(code=code, defaults={"nom": nom})[0]
                  for code, nom in VILLES}
        agents, collecteurs = {}, {}
        for code, nom in VILLES:
            agents[code], _ = Utilisateur.objects.get_or_create(
                telephone=STAFF[code]["agent"],
                defaults={"role": Role.AGENT, "nom": f"Agent {nom}", "ville": villes[code]},
            )
            collecteurs[code], cree = Utilisateur.objects.get_or_create(
                telephone=STAFF[code]["collecteur"],
                defaults={"role": Role.COLLECTEUR, "nom": f"Collecteur {nom}", "ville": villes[code]},
            )
            if cree or not collecteurs[code].has_usable_password():
                collecteurs[code].set_password("ecocity")
                collecteurs[code].save(update_fields=["password"])

        zones = []
        for code, nom, coin, cote, jours, plancher, cap, _pt, ville_code in ZONES:
            zones.append(
                creer_zone(
                    code=code, nom=nom, polygone=carre(*coin, cote),
                    jours=jours, prix_plancher=plancher, capacite_cible=cap,
                    ville=villes[ville_code],
                )
            )
        self.stdout.write(self.style.SUCCESS(f"{len(zones)} zones créées dans {len(villes)} villes."))

        actifs = []
        for nom, tel, zi, statut, tarif, volume, nbp, avec_qr in CLIENTS:
            pt = ZONES[zi][7]
            agent = agents[ZONES[zi][8]]
            dom = enroler_domicile(
                nom=nom, telephone=tel, position=Point(*pt), precision_gps=7.0,
                repere=f"{ZONES[zi][1]} — {nom.split()[0]}", nb_personnes=nbp, volume=volume,
                agent=agent,
            )
            if statut != StatutCycleVie.PROSPECT:
                dom.statut = statut
                dom.save(update_fields=["statut", "modifie_le"])
            if avec_qr:
                attribuer_qr(dom)
            # Tarif : au-dessus du plancher -> validé ; sous le plancher -> en attente.
            fiche = proposer_tarif(
                domicile=dom, montant_mensuel=tarif, auteur=agent,
                motif="tarif négocié à l'enrôlement", applicable_a_partir_du=debut_tarif,
            )
            if statut == StatutCycleVie.ACTIF and fiche.statut == StatutFiche.VALIDEE:
                actifs.append(dom)

        self.stdout.write(self.style.SUCCESS(f"{len(CLIENTS)} clients/domiciles créés."))

        # Abonnements + programme généré pour les domiciles actifs au tarif validé.
        total_collectes = 0
        doms_collectes = []
        for dom in actifs:
            _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=hier)
            total_collectes += len(collectes)
            if collectes:
                doms_collectes.append((dom, collectes))
        self.stdout.write(
            self.style.SUCCESS(f"{len(actifs)} abonnements, {total_collectes} collectes planifiées.")
        )

        # Démo terrain : une tournée en cours (1 passage validé) + une décision en attente.
        self._demo_terrain(doms_collectes, collecteurs)

        self.stdout.write(self.style.SUCCESS("Admin démo : téléphone +237600000000 / mot de passe « ecocity »."))

    def _demo_terrain(self, doms_collectes, collecteurs):
        if not doms_collectes:
            return

        def _horo(jour):
            return dt.datetime(jour.year, jour.month, jour.day, 8, 0, tzinfo=FUSEAU_DOUALA)

        def _collecteur_de(dom):
            # Le collecteur doit être de la même ville que la tournée (cloisonnement).
            return collecteurs[dom.client.ville.code]

        # Passage validé sur la 1ʳᵉ collecte du 1ᵉʳ domicile actif.
        dom1, collectes1 = doms_collectes[0]
        c1 = next((c for c in collectes1 if c.statut == StatutCollecte.PLANIFIEE), None)
        if c1 is not None:
            col1 = _collecteur_de(dom1)
            c1.tournee.collecteur = col1
            c1.tournee.save(update_fields=["collecteur"])
            prendre_service(tournee=c1.tournee, collecteur=col1, km_depart=1000,
                            checklist={"pneus": True, "freins": True, "bache": True})
            valider_passage(c1, collecteur=col1, identifiant="seed-passage-1",
                            horodatage_appareil=_horo(c1.date_effective), position=dom1.position,
                            methode=MethodePassage.QR)

        # Incident « client absent » -> décision en attente (sur une autre collecte).
        cible = None
        for dom, collectes in doms_collectes:
            for c in collectes:
                if c.statut == StatutCollecte.PLANIFIEE and (c1 is None or c.pk != c1.pk):
                    cible = (dom, c)
                    break
            if cible:
                break
        if cible is not None:
            dom2, c2 = cible
            col2 = _collecteur_de(dom2)
            c2.tournee.collecteur = col2
            c2.tournee.save(update_fields=["collecteur"])
            declarer_incident(c2, collecteur=col2, identifiant="seed-incident-1",
                              horodatage_appareil=_horo(c2.date_effective), position=dom2.position,
                              statut=StatutPassage.CLIENT_ABSENT, photo="demo/absent.jpg")
        self.stdout.write(self.style.SUCCESS("Démo terrain : 1 passage validé, 1 décision en attente."))
