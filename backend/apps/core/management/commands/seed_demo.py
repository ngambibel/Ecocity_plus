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
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import aujourdhui
from apps.planification.models import CollectePlanifiee, Tournee
from apps.planification.services import souscrire
from apps.tarification.models import FicheTarifaire, StatutFiche
from apps.tarification.services import proposer_tarif
from apps.zones.models import JourFerie, Zone
from apps.zones.services import creer_zone


def carre(x0, y0, cote):
    p = Polygon([(x0, y0), (x0 + cote, y0), (x0 + cote, y0 + cote), (x0, y0 + cote), (x0, y0)])
    return MultiPolygon(p)


# (code, nom, coin bas-gauche, côté, jours, plancher, capacité, point intérieur)
ZONES = [
    ("Z1", "Akwa", (9.70, 4.050), 0.020, [0, 3], 3000, 120, (9.705, 4.055)),
    ("Z2", "Bonanjo", (9.68, 4.030), 0.015, [1, 4], 3500, 100, (9.685, 4.037)),
    ("Z3", "Deido", (9.73, 4.060), 0.015, [2, 5], 3000, 90, (9.735, 4.065)),
    ("Z4", "Bonabéri", (9.66, 4.070), 0.015, [0, 3], 4000, 110, (9.667, 4.077)),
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
            for modele in (CollectePlanifiee, Tournee, Abonnement, Absence,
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
        agent, _ = Utilisateur.objects.get_or_create(
            telephone="+237600000001", defaults={"role": Role.AGENT, "nom": "Agent Démo"}
        )

        zones = []
        for code, nom, coin, cote, jours, plancher, cap, _pt in ZONES:
            zones.append(
                creer_zone(
                    code=code, nom=nom, polygone=carre(*coin, cote),
                    jours=jours, prix_plancher=plancher, capacite_cible=cap,
                )
            )
        self.stdout.write(self.style.SUCCESS(f"{len(zones)} zones créées."))

        actifs = []
        for nom, tel, zi, statut, tarif, volume, nbp, avec_qr in CLIENTS:
            pt = ZONES[zi][7]
            dom = enroler_domicile(
                nom=nom, telephone=tel, position=Point(*pt), precision_gps=7.0,
                repere=f"{ZONES[zi][1]} — {nom.split()[0]}", nb_personnes=nbp, volume=volume,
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
        for dom in actifs:
            _abo, collectes = souscrire(domicile=dom, duree_mois=1, date_paiement=hier)
            total_collectes += len(collectes)
        self.stdout.write(
            self.style.SUCCESS(f"{len(actifs)} abonnements, {total_collectes} collectes planifiées.")
        )
        self.stdout.write(self.style.SUCCESS("Admin démo : téléphone +237600000000 / mot de passe « ecocity »."))
