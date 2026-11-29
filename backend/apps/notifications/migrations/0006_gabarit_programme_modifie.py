"""Seed du gabarit « programme de collecte modifié » (push + e-mail).

Envoyé au client quand les passages des tricycles changent ses jours de collecte.
Variables : {client}, {domicile}, {jours}. Idempotent.
"""

from django.db import migrations

GABARITS = [
    ("programme_modifie", "Tes jours de collecte ont changé",
     "{client}, le programme de collecte de ton domicile a été mis à jour. "
     "Nouveaux jours de passage : {jours}."),
]

CANAUX = ("push", "email")


def seed(apps, schema_editor):
    ModeleMessage = apps.get_model("notifications", "ModeleMessage")
    for evenement, sujet, corps in GABARITS:
        for canal in CANAUX:
            ModeleMessage.objects.get_or_create(
                evenement=evenement,
                canal=canal,
                defaults={"sujet": sujet, "corps": corps, "actif": True},
            )


def desinstaller(apps, schema_editor):
    ModeleMessage = apps.get_model("notifications", "ModeleMessage")
    ModeleMessage.objects.filter(
        evenement__in=[e for e, _, _ in GABARITS], canal__in=CANAUX
    ).delete()


class Migration(migrations.Migration):
    dependencies = [("notifications", "0005_gabarits_relances_quotidiennes")]
    operations = [migrations.RunPython(seed, desinstaller)]
