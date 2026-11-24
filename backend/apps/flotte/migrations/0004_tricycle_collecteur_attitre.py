"""Tricycle attitré à un collecteur (engin par défaut, repris à la planification).

Lien quasi 1-1 : un collecteur n'est attitré qu'à un seul tricycle (contrainte d'unicité
partielle sur `collecteur_attitre` non nul).
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("flotte", "0003_tricycle_ville_obligatoire"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="tricycle",
            name="collecteur_attitre",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="tricycles_attitres",
                to=settings.AUTH_USER_MODEL,
                verbose_name="collecteur attitré",
            ),
        ),
        migrations.AddConstraint(
            model_name="tricycle",
            constraint=models.UniqueConstraint(
                condition=models.Q(("collecteur_attitre__isnull", False)),
                fields=("collecteur_attitre",),
                name="un_tricycle_attitre_par_collecteur",
            ),
        ),
    ]
