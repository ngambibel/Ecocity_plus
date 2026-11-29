"""Seed des gabarits de rappel quotidien (J-7, J-6, J-4, J-3, J-1).

Complète J-5/J-2/J-0 déjà seedés (migration 0003) pour couvrir **chaque jour** des 7 derniers
jours de l'abonnement (apps/abonnements/relances.py → `relance_{type}`). Idempotent.
Variables : {client}, {domicile}, {fin}.
"""

from django.db import migrations

GABARITS = [
    ("relance_j7", "Ton abonnement expire dans 7 jours",
     "{client}, ton abonnement EcoCity expire le {fin}. Pense à le renouveler pour garder ta collecte."),
    ("relance_j6", "Ton abonnement expire dans 6 jours",
     "{client}, plus que 6 jours avant l'expiration ({fin}). Renouvelle pour éviter toute coupure."),
    ("relance_j4", "Ton abonnement expire dans 4 jours",
     "{client}, plus que 4 jours avant l'expiration ({fin}). Renouvelle dès maintenant."),
    ("relance_j3", "Ton abonnement expire dans 3 jours",
     "{client}, plus que 3 jours avant l'expiration ({fin}). Renouvelle pour garder ta collecte."),
    ("relance_j1", "Ton abonnement expire demain",
     "{client}, ton abonnement expire demain ({fin}). Renouvelle aujourd'hui pour ne pas être suspendu."),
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
    dependencies = [("notifications", "0004_gabarit_commande_gaz")]
    operations = [migrations.RunPython(seed, desinstaller)]
