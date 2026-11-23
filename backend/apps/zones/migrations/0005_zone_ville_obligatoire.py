"""Étape 10.1 : `Zone.ville` devient obligatoire (après rétro-remplissage en 0004)."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("zones", "0004_ville_douala_defaut"),
    ]

    operations = [
        migrations.AlterField(
            model_name="zone",
            name="ville",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="zones",
                to="zones.ville",
                verbose_name="ville",
            ),
        ),
    ]
