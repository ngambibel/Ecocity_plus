"""Démo « vitrine » : peuple une journée réaliste AUJOURD'HUI pour voir les écrans remplis.

Crée 3 zones de démo dont un jour de collecte tombe aujourd'hui, des collecteurs/tricycles,
des domiciles abonnés, puis simule la matinée en cours : prises de service, passages validés,
incidents (→ décisions), une panne, des paiements (réussis / en attente / écart / espèces),
un plein de carburant et des agrégats du mois précédent (rentabilité).

**Rejouable** : à chaque appel, l'état du jour des zones de démo est réinitialisé puis rejoué.
Non destructif pour les autres données (zones de démo préfixées « ZD », téléphones « +23788… »).
"""

from __future__ import annotations

import datetime as dt
import random

from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.abonnements.models import Abonnement, StatutAbonnement
from apps.clients.services import attribuer_qr, enroler_domicile
from apps.collectes.models import (
    MethodePassage,
    Passage,
    PriseService,
    StatutPassage,
    VidageDecharge,
)
from apps.collectes.services import declarer_incident, prendre_service, valider_passage
from apps.comptes.models import Role, Utilisateur
from apps.core.dates import FUSEAU_DOUALA, aujourdhui
from apps.flotte.models import Maintenance, Panne, PlanMaintenance, StatutTricycle, Tricycle
from apps.flotte.services import affecter_tricycle, enregistrer_plein
from apps.paiements.models import (
    EvenementWebhook,
    MoyenPaiement,
    Operateur,
    OriginePaiement,
    Paiement,
    StatutPaiement,
)
from apps.paiements.references import nouvelle_reference
from apps.paiements.services import prochain_numero_recu
from apps.planification.models import CollectePlanifiee, StatutCollecte, StatutTournee, Tournee
from apps.planification.services import affecter_collecteur, generer_programme
from apps.rapports.models import FaitTricycleMois, FaitZoneMois
from apps.tarification.services import proposer_tarif

ZONES = [
    ("ZD1", "Bonapriso (démo)", 9.78, 3.980, "mtn"),
    ("ZD2", "Makepe (démo)", 9.78, 3.995, "orange"),
    ("ZD3", "Deïdo (démo)", 9.78, 4.010, "mtn"),
]
NB_DOMICILES = 16
TARIF = 5000


class Command(BaseCommand):
    help = "Peuple une démo « vitrine » du jour (écrans remplis comme les maquettes)."

    @transaction.atomic
    def handle(self, *args, **options):
        rng = random.Random(7)
        auj = aujourdhui()
        jours = sorted({auj.weekday(), (auj.weekday() + 3) % 7})

        sup = self._user("+237880000001", Role.SUPERVISEUR, "Superviseur Démo")
        agent = self._user("+237880000002", Role.AGENT, "Agent Démo")
        collecteurs = [
            self._user("+23788000011" + str(i), Role.COLLECTEUR, nom)
            for i, nom in enumerate(["Paul Mboma", "Junior Eyoum", "Hervé Kana"])
        ]

        zones, tricycles = [], []
        for i, (code, nom, x, y, _op) in enumerate(ZONES):
            zone = self._zone(code, nom, x, y, jours)
            zones.append(zone)
            tri, _ = Tricycle.objects.get_or_create(
                code=f"T{i + 1}D", defaults={"immatriculation": f"LT 48{i}1 D", "zone": zone, "km": 12000 + i * 1500}
            )
            tri.statut = StatutTricycle.DISPONIBLE
            tri.zone = zone
            tri.save()
            tricycles.append(tri)

        # Domiciles + abonnements (créés une fois).
        self._domiciles(zones, agent, sup, auj)

        # (Ré)génère les collectes/tournées (idempotent) puis réinitialise l'état du jour.
        for abo in Abonnement.objects.filter(domicile__zone__in=zones, statut=StatutAbonnement.ACTIF):
            generer_programme(abo)
        self._reset_jour(zones, auj, tricycles)

        # Simule la matinée en cours.
        self._simuler(zones, collecteurs, tricycles, sup, auj, rng)

        # Paiements du jour + agrégats du mois précédent.
        self._paiements(zones, sup, auj, rng)
        self._carburant_maintenance(tricycles, collecteurs[0], auj)
        self._rentabilite_mois_precedent(zones, tricycles, auj)

        self.stdout.write(self.style.SUCCESS(
            "Vitrine prête : ouvre http://localhost:8001/ (tableau de bord), /rentabilite/, /paiements/, /decisions/, /flotte/…"
        ))

    # --- Briques -------------------------------------------------------------
    def _user(self, tel, role, nom):
        u, cree = Utilisateur.objects.get_or_create(telephone=tel, defaults={"role": role, "nom": nom})
        if cree:
            u.set_password("ecocity")
            u.save()
        return u

    def _zone(self, code, nom, x, y, jours):
        from apps.zones.models import Zone
        from apps.zones.services import creer_zone

        zone = Zone.objects.filter(code=code).first()
        poly = MultiPolygon(Polygon([(x, y), (x + 0.012, y), (x + 0.012, y + 0.012), (x, y + 0.012), (x, y)]))
        if zone is None:
            zone = creer_zone(code=code, nom=nom, polygone=poly, jours=jours, prix_plancher=3500, capacite_cible=40)
        else:
            zone.jours = jours
            zone.save(update_fields=["jours"])
        return zone

    def _domiciles(self, zones, agent, sup, auj):
        from apps.paiements.services import encaisser_especes

        for zi, zone in enumerate(zones):
            existants = zone.domiciles.count()
            for i in range(existants, NB_DOMICILES):
                x = zone.polygone[0].centroid.x + (i % 4) * 0.001
                y = zone.polygone[0].centroid.y + (i // 4) * 0.001
                tel = f"+23788{zi}{i:05d}00"
                dom = enroler_domicile(
                    nom=f"Client {zone.code}-{i:02d}", telephone=tel,
                    position=Point(x, y), precision_gps=6.0,
                    repere=f"{zone.nom} · porte {i}", nb_personnes=4,
                )
                attribuer_qr(dom)
                proposer_tarif(domicile=dom, montant_mensuel=TARIF, auteur=agent,
                               applicable_a_partir_du=auj - dt.timedelta(days=60))
                # Abonnement couvrant aujourd'hui.
                if not Abonnement.objects.filter(domicile=dom, statut=StatutAbonnement.ACTIF).exists():
                    encaisser_especes(domicile=dom, encaisse_par=sup, date_paiement=auj - dt.timedelta(days=10))

    def _reset_jour(self, zones, auj, tricycles):
        tournees = Tournee.objects.filter(zone__in=zones, date=auj)
        Passage.objects.filter(collecte__tournee__in=tournees).delete()
        PriseService.objects.filter(tournee__in=tournees).delete()
        VidageDecharge.objects.filter(tournee__in=tournees).delete()
        Panne.objects.filter(tournee__in=tournees).delete()
        CollectePlanifiee.objects.filter(tournee__in=tournees).exclude(
            statut__in=[StatutCollecte.ANNULEE_FERIE, StatutCollecte.RETIREE_ABSENCE]
        ).update(statut=StatutCollecte.PLANIFIEE)
        tournees.update(statut=StatutTournee.PLANIFIEE, collecteur=None, tricycle=None)
        for t in tricycles:
            t.statut = StatutTricycle.DISPONIBLE
            t.save(update_fields=["statut"])

    def _simuler(self, zones, collecteurs, tricycles, sup, auj, rng):
        quand = dt.datetime(auj.year, auj.month, auj.day, 8, 0, tzinfo=FUSEAU_DOUALA)
        for zi, zone in enumerate(zones):
            tournee = Tournee.objects.filter(zone=zone, date=auj).first()
            if tournee is None:
                continue
            collecteur, tricycle = collecteurs[zi], tricycles[zi]
            affecter_collecteur(tournee, collecteur, acteur=sup)
            affecter_tricycle(tournee, tricycle, acteur=sup)
            prendre_service(tournee=tournee, collecteur=collecteur, km_depart=tricycle.km,
                            checklist={"pneus": True, "freins": True, "bache": True, "eclairage": True})
            planifiees = list(tournee.collectes.filter(statut=StatutCollecte.PLANIFIEE)
                              .select_related("domicile").order_by("ordre"))
            # Dernière zone : panne après ~55 % ; sinon ~70 %.
            part = 0.55 if zi == len(zones) - 1 else rng.uniform(0.62, 0.76)
            cible = int(len(planifiees) * part)
            incidents = 0
            for n, c in enumerate(planifiees[:cible]):
                if incidents < 2 and n in (2, 5):
                    declarer_incident(c, collecteur=collecteur, identifiant=f"vit-inc-{c.pk}",
                                      horodatage_appareil=quand, position=c.domicile.position,
                                      statut=StatutPassage.CLIENT_ABSENT, photo="absent.jpg", precision_gps=6.0)
                    incidents += 1
                    continue
                photo = rng.random() < 0.1
                valider_passage(c, collecteur=collecteur, identifiant=f"vit-{c.pk}",
                                horodatage_appareil=quand, position=c.domicile.position, precision_gps=6.0,
                                methode=MethodePassage.PHOTO if photo else MethodePassage.QR,
                                photo="jauge.jpg" if photo else "")
            VidageDecharge.objects.create(tournee=tournee, heure=quand + dt.timedelta(hours=2))
            if zi == len(zones) - 1:
                tricycle.statut = StatutTricycle.EN_PANNE
                tricycle.save(update_fields=["statut"])
                Panne.objects.create(tricycle=tricycle, tournee=tournee,
                                     survenue_le=quand + dt.timedelta(hours=2, minutes=42),
                                     description="chaîne cassée en tournée")

    def _paiements(self, zones, sup, auj, rng):
        import datetime as _dt

        from django.utils import timezone

        doms = [d for z in zones for d in z.domiciles.all()[:6]]
        maintenant = timezone.now()

        def _paie(dom, statut, operateur, origine, minutes):
            return Paiement.objects.create(
                client=dom.client, domicile=dom, montant=TARIF, duree_mois=1,
                moyen=MoyenPaiement.MOBILE_MONEY, statut=statut, operateur=operateur, origine=origine,
                payeur=dom.client.telephone, reference_interne=nouvelle_reference("PAY"),
                cree_le=maintenant - _dt.timedelta(minutes=minutes),
            )

        # Réussis récents (flux du dashboard).
        for i, dom in enumerate(doms[:6]):
            op = Operateur.MTN if i % 2 == 0 else Operateur.ORANGE
            orig = OriginePaiement.BOUTON if i % 2 == 0 else OriginePaiement.SCAN_QR
            _paie(dom, StatutPaiement.CONFIRME, op, orig, 5 + i * 7)
        # En attente.
        _paie(doms[6], StatutPaiement.EN_ATTENTE, Operateur.ORANGE, OriginePaiement.BOUTON, 3)
        # Écart de montant (à examiner).
        p_ecart = _paie(doms[7], StatutPaiement.EN_ATTENTE, Operateur.MTN, OriginePaiement.BOUTON, 90)
        EvenementWebhook.objects.get_or_create(
            fournisseur="campay", identifiant=f"CP-{p_ecart.reference_interne}",
            defaults={"payload": {"status": "SUCCESSFUL", "amount": "3500"},
                      "reference": p_ecart.reference_interne, "paiement": p_ecart,
                      "traite": True, "resultat": "ecart_montant"},
        )
        # Espèces (reçu numéroté).
        for dom in doms[8:10]:
            Paiement.objects.create(
                client=dom.client, domicile=dom, montant=TARIF, duree_mois=1,
                moyen=MoyenPaiement.ESPECES, statut=StatutPaiement.CONFIRME,
                origine=OriginePaiement.SUPERVISEUR, numero_recu=prochain_numero_recu(), encaisse_par=sup,
            )

    def _carburant_maintenance(self, tricycles, collecteur, auj):
        enregistrer_plein(tricycles[0], litres=4.5, cout=3735, km=tricycles[0].km, date=auj, par=collecteur)
        plan, _ = PlanMaintenance.objects.get_or_create(
            tricycle=tricycles[1], libelle="Vidange", defaults={"seuil_km": 1500}
        )
        # Pousse le compteur près du seuil pour l'alerte.
        Maintenance.objects.get_or_create(
            tricycle=tricycles[1], plan=plan, date=auj - dt.timedelta(days=20),
            defaults={"type": "vidange", "cout": 8000, "km": tricycles[1].km - 1400},
        )

    def _rentabilite_mois_precedent(self, zones, tricycles, auj):
        a, m = (auj.year - 1, 12) if auj.month == 1 else (auj.year, auj.month - 1)
        valeurs = [(812000, 161000), (796000, 158000), (158000, 173000)]  # dernière zone en perte
        for zone, (rev, cout) in zip(zones, valeurs, strict=False):
            FaitZoneMois.objects.update_or_create(
                zone=zone, annee=a, mois=m,
                defaults={"n_effectuees": 300, "n_manquees": 6, "revenu": rev,
                          "cout_total": cout, "marge": rev - cout},
            )
            # Mois antérieur (pour « 2 mois de suite » sur la zone en perte).
            a2, m2 = (a - 1, 12) if m == 1 else (a, m - 1)
            FaitZoneMois.objects.update_or_create(
                zone=zone, annee=a2, mois=m2,
                defaults={"n_effectuees": 290, "n_manquees": 8, "revenu": rev - 20000,
                          "cout_total": cout, "marge": (rev - 20000) - cout},
            )
        for i, tri in enumerate(tricycles):
            FaitTricycleMois.objects.update_or_create(
                tricycle=tri, annee=a, mois=m,
                defaults={"km": 1800 + i * 100, "litres": 70 + i * 5,
                          "cout_carburant": 58000 + i * 4000, "cout_maintenance": 12000},
            )
