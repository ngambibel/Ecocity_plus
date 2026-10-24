"""Migration initiale : active les extensions PostgreSQL requises.

- postgis    : géométries/géographies (zones, domiciles, géorepérage 50 m).
- btree_gist : contraintes d'exclusion sur les périodes d'abonnement
               (pas deux abonnements qui se chevauchent pour un domicile, Étape 4).

Elle doit s'exécuter avant toute migration portant de la géométrie ou une
ExclusionConstraint.
"""

from django.contrib.postgres.operations import BtreeGistExtension, CreateExtension
from django.db import migrations


class Migration(migrations.Migration):
    initial = True
    dependencies: list = []

    operations = [
        CreateExtension("postgis"),
        BtreeGistExtension(),
    ]
