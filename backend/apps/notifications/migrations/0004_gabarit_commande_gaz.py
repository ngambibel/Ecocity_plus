"""Seed du gabarit « nouvelle commande de gaz » (push + e-mail).

Destiné au personnel de la ville (gérants, agents, livreurs). Idempotent (get_or_create).
Sans ce gabarit, `notifier()` ignore silencieusement l'événement `commande_gaz`.
"""

from django.db import migrations

GABARITS = [
    ("commande_gaz", "Nouvelle commande de gaz — {client}",
     "{quantite} × {format} à livrer ({montant} FCFA, {reglement}). "
     "Client {client} — {ville}. Repère : {repere}."),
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
    dependencies = [("notifications", "0003_gabarits_push_email")]
    operations = [migrations.RunPython(seed, desinstaller)]
