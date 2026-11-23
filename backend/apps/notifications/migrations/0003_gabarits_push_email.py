"""Seed des gabarits de notification (push + e-mail) pour les événements clés.

Idempotent : `get_or_create` par (événement, canal). Permet au push/e-mail de partir
réellement une fois un appareil/une adresse disponible (sinon `notifier()` ignore).
"""

from django.db import migrations

# (événement, titre/sujet, corps). Variables disponibles selon l'émetteur.
GABARITS = [
    # Rappels de réabonnement (apps/abonnements/relances.py → `relance_{type}`).
    ("relance_j5", "Ton abonnement expire bientôt",
     "{client}, ton abonnement EcoCity expire le {fin}. Pense à renouveler pour garder ta collecte."),
    ("relance_j2", "Plus que 2 jours",
     "{client}, ton abonnement expire le {fin}. Renouvelle maintenant pour éviter toute interruption."),
    ("relance_j0", "Ton abonnement expire aujourd'hui",
     "{client}, ton abonnement EcoCity expire aujourd'hui ({fin}). Renouvelle pour continuer la collecte."),
    ("relance_suspension", "Abonnement suspendu",
     "{client}, faute de renouvellement, ta collecte est suspendue. Renouvelle pour la réactiver."),
    # Nouveau prospect (apps/clients → notifier_administrateurs).
    ("prospect_inscrit", "Nouveau prospect : {nom}",
     "{nom} ({telephone}) s'est inscrit — zone {zone}. À confirmer sur place."),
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
    evenements = [e for e, _, _ in GABARITS]
    ModeleMessage.objects.filter(evenement__in=evenements, canal__in=CANAUX).delete()


class Migration(migrations.Migration):
    dependencies = [("notifications", "0002_alter_message_evenement_and_more")]
    operations = [migrations.RunPython(seed, desinstaller)]
