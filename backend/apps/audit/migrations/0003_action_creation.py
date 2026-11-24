"""Nouvelles actions d'audit : création d'utilisateur/tricycle et affectation de tricycle attitré."""

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("audit", "0002_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="journalaudit",
            name="action",
            field=models.CharField(
                choices=[
                    ("modif_tarif", "Modification de tarif"),
                    ("paiement_especes", "Paiement en espèces"),
                    ("annulation_collecte", "Annulation de collecte"),
                    ("decision_ferie", "Décision de jour férié"),
                    ("absence", "Saisie ou modification d'absence"),
                    ("decision_absent", "Décision sur un client absent"),
                    ("reaffectation", "Réaffectation de tournée"),
                    ("desactivation_utilisateur", "Désactivation d'utilisateur"),
                    ("creation_utilisateur", "Création d'utilisateur"),
                    ("creation_tricycle", "Création de tricycle"),
                    ("affectation_tricycle", "Affectation de tricycle attitré"),
                ],
                db_index=True,
                max_length=40,
            ),
        ),
    ]
