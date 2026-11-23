"""Migration de données (Étape 10.1) : ville par défaut « Douala » + rétro-remplissage.

Rien n'étant en production, on crée une ville par défaut et on y rattache toutes les
données existantes (zones, clients, tricycles) ainsi que le personnel non-administrateur.
Les administrateurs restent sans ville (accès global).
"""

from django.db import migrations

CODE_DEFAUT = "DLA"
NOM_DEFAUT = "Douala"


def creer_ville_defaut(apps, schema_editor):
    Ville = apps.get_model("zones", "Ville")
    Zone = apps.get_model("zones", "Zone")
    Client = apps.get_model("clients", "Client")
    Tricycle = apps.get_model("flotte", "Tricycle")
    Utilisateur = apps.get_model("comptes", "Utilisateur")

    ville, _ = Ville.objects.get_or_create(
        code=CODE_DEFAUT, defaults={"nom": NOM_DEFAUT, "actif": True}
    )

    Zone.objects.filter(ville__isnull=True).update(ville=ville)
    Client.objects.filter(ville__isnull=True).update(ville=ville)
    Tricycle.objects.filter(ville__isnull=True).update(ville=ville)
    # Tout le personnel sauf les administrateurs (accès global) est rattaché à la ville.
    Utilisateur.objects.filter(ville__isnull=True).exclude(role="administrateur").update(
        ville=ville
    )


def retablir(apps, schema_editor):
    # On ne détruit pas les données : rétro-migration sans effet (la ville reste).
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("zones", "0003_ville_historicalville_historicalzone_ville_and_more"),
        ("clients", "0004_client_ville"),
        ("comptes", "0002_utilisateur_ville"),
        ("flotte", "0002_tricycle_ville"),
    ]

    operations = [
        migrations.RunPython(creer_ville_defaut, retablir),
    ]
