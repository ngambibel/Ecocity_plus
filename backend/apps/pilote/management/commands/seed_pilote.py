"""Simule un pilote de 4 semaines sur une zone dense, pour peupler l'écran Pilote.

Reproduit en local le déroulé de l'Étape 6 (sans collecte réelle) : enrôlement d'une zone
dense (QR), encaissements espèces (antidatés), férié avec décision et absence réelle, puis
4 semaines de collecte via les **vrais services terrain** (prise de service, validation
géorepérée, vidages, clôture). Non destructif : s'arrête si la zone pilote existe déjà.
"""

from __future__ import annotations

import datetime as dt
import random

from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.clients.models import Absence
from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import MethodePassage
from apps.collectes.services import (
    cloturer_service,
    enregistrer_vidage,
    prendre_service,
    valider_passage,
)
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import FUSEAU_DOUALA, aujourdhui
from apps.paiements.services import encaisser_especes
from apps.planification.models import StatutCollecte, Tournee
from apps.planification.services import appliquer_absence, appliquer_decision_jour_ferie
from apps.tarification.services import proposer_tarif
from apps.zones.models import DecisionFerie, JourFerie, Zone
from apps.zones.services import creer_zone

CODE_ZONE = "ZP"
NB_DOMICILES = 36
TARIF = 2000
#: Part des arrêts réellement collectés (le reste → manqué à la clôture).
TAUX_COLLECTE = 0.98
#: Part des collectes validées par photo (donc « suspectes »).
PART_PHOTO = 0.12


class Command(BaseCommand):
    help = "Simule un pilote de 4 semaines sur une zone dense (écran /pilote/)."

    def add_arguments(self, parser):
        parser.add_argument("--domiciles", type=int, default=NB_DOMICILES)

    @transaction.atomic
    def handle(self, *args, **options):
        if Zone.objects.filter(code=CODE_ZONE).exists():
            self.stdout.write(
                self.style.WARNING(
                    f"Zone pilote « {CODE_ZONE} » déjà présente — réinitialise la base pour rejouer."
                )
            )
            return

        rng = random.Random(42)
        n = options["domiciles"]
        aujourd = aujourdhui()
        debut = aujourd - dt.timedelta(days=28)  # début du pilote (il y a 4 semaines)

        self._creer_zone()
        sup, collecteur, agent = self._creer_equipe()
        domiciles = self._enroler(n, agent, sup, debut, rng)
        self._ferie_et_absence(domiciles, sup, debut)
        passages, manquees = self._collecter(collecteur, debut, aujourd, rng)

        self.stdout.write(self.style.SUCCESS(
            f"Pilote prêt : zone {CODE_ZONE}, {len(domiciles)} domiciles, "
            f"{passages} passages validés, {manquees} manqués. Voir /pilote/."
        ))

    # --- Construction --------------------------------------------------------
    def _creer_zone(self) -> Zone:
        # Aire libre, hors des zones de démonstration (creer_zone refuse tout chevauchement).
        poly = MultiPolygon(
            Polygon([(9.750, 4.000), (9.759, 4.000), (9.759, 4.009), (9.750, 4.009), (9.750, 4.000)])
        )
        return creer_zone(
            code=CODE_ZONE, nom="Akwa Pilote", polygone=poly,
            jours=[0, 3], prix_plancher=TARIF, capacite_cible=NB_DOMICILES,
        )

    def _creer_equipe(self):
        sup, _ = Utilisateur.objects.get_or_create(
            telephone="+237710000001", defaults={"role": Role.SUPERVISEUR, "nom": "Superviseur Pilote"}
        )
        collecteur, _ = Utilisateur.objects.get_or_create(
            telephone="+237710000002", defaults={"role": Role.COLLECTEUR, "nom": "Collecteur Pilote"}
        )
        agent, _ = Utilisateur.objects.get_or_create(
            telephone="+237710000003", defaults={"role": Role.AGENT, "nom": "Agent Pilote"}
        )
        return sup, collecteur, agent

    def _enroler(self, n, agent, sup, debut, rng):
        domiciles = []
        for i in range(1, n + 1):
            pos = Point(9.750 + rng.uniform(0, 0.009), 4.000 + rng.uniform(0, 0.009))
            dom = enroler_domicile(
                nom=f"Foyer {i:02d}", telephone=f"+23769{i:07d}",
                position=pos, precision_gps=rng.uniform(3, 12),
            )
            attribuer_qr(dom)
            proposer_tarif(
                domicile=dom, montant_mensuel=TARIF, auteur=agent,
                applicable_a_partir_du=debut - dt.timedelta(days=7),
            )
            encaisser_especes(domicile=dom, encaisse_par=sup, date_paiement=debut)
            domiciles.append(dom)
        self.stdout.write(f"  {len(domiciles)} domiciles enrôlés + abonnés (espèces).")
        return domiciles

    def _ferie_et_absence(self, domiciles, sup, debut):
        # Un férié reporté (teste la décision manuelle).
        ferie_date = debut + dt.timedelta(days=10)
        ferie = JourFerie.objects.create(
            date=ferie_date, nom="Jour férié (pilote)",
            decision=DecisionFerie.REPORTER, date_report=ferie_date + dt.timedelta(days=1),
            decide_par=sup,
        )
        appliquer_decision_jour_ferie(ferie, acteur=sup)

        # Une absence réelle sur un domicile.
        absence = Absence.objects.create(
            domicile=domiciles[0], debut=debut + dt.timedelta(days=5),
            fin=debut + dt.timedelta(days=9), motif="Voyage (pilote)",
        )
        appliquer_absence(absence, acteur=sup)
        self.stdout.write("  1 férié (reporté) + 1 absence appliqués.")

    # --- Simulation de la collecte ------------------------------------------
    def _collecter(self, collecteur, debut, aujourd, rng):
        tournees = (
            Tournee.objects.filter(zone__code=CODE_ZONE, date__gte=debut, date__lte=aujourd)
            .order_by("date")
        )
        km = 1000
        total_valides = 0
        total_manques = 0
        for tournee in tournees:
            if hasattr(tournee, "prise_service"):
                continue
            prise = prendre_service(
                tournee=tournee, collecteur=collecteur, km_depart=km,
                checklist={"pneus": True, "freins": True, "bache": True, "carburant": True},
            )
            quand = dt.datetime(tournee.date.year, tournee.date.month, tournee.date.day, 8, 0, tzinfo=FUSEAU_DOUALA)
            planifiees = list(tournee.collectes.filter(statut=StatutCollecte.PLANIFIEE).select_related("domicile"))
            for c in planifiees:
                if rng.random() > TAUX_COLLECTE:
                    continue  # non visité → deviendra « manqué » à la clôture
                photo = rng.random() < PART_PHOTO
                valider_passage(
                    c, collecteur=collecteur,
                    identifiant=f"pilote-{c.pk}", horodatage_appareil=quand,
                    position=c.domicile.position, precision_gps=rng.uniform(3, 12),
                    methode=MethodePassage.PHOTO if photo else MethodePassage.QR,
                    photo="pilote.jpg" if photo else "",
                )
                total_valides += 1
            # Un ou deux vidages à la décharge selon la charge.
            for _ in range(1 + (len(planifiees) > 20)):
                enregistrer_vidage(tournee)
            km += rng.randint(9, 22)
            total_manques += cloturer_service(prise, km_arrivee=km)
        return total_valides, total_manques
