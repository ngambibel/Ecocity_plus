"""Étape 10.1 : `Tricycle.ville` devient obligatoire (après rétro-remplissage en zones.0004)."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("flotte", "0002_tricycle_ville"),
        # Le rétro-remplissage des villes vit dans zones : doit précéder le passage NOT NULL.
        ("zones", "0004_ville_douala_defaut"),
    ]

    operations = [
        migrations.AlterField(
            model_name="tricycle",
            name="ville",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="tricycles",
                to="zones.ville",
                verbose_name="ville",
            ),
        ),
    ]
