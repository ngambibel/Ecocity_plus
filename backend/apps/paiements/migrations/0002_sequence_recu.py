"""Séquence PostgreSQL alimentant les numéros de reçu des paiements espèces.

Une vraie séquence (et non un compteur en table) garantit des numéros monotones même en
cas de transactions concurrentes ; un numéro alloué puis annulé laisse un trou, ce qui est
le comportement attendu d'un registre de reçus.
"""

from django.db import migrations

from apps.paiements.models import SEQUENCE_RECU


class Migration(migrations.Migration):
    dependencies = [
        ("paiements", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=f"CREATE SEQUENCE IF NOT EXISTS {SEQUENCE_RECU} START WITH 1 INCREMENT BY 1;",
            reverse_sql=f"DROP SEQUENCE IF EXISTS {SEQUENCE_RECU};",
        ),
    ]
