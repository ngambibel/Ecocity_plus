"""Service d'audit : une seule porte d'entrée pour écrire au journal."""

from django.contrib.contenttypes.models import ContentType
from django.db import models

from apps.audit.models import Action, JournalAudit


def journaliser(
    *,
    acteur=None,
    action: str,
    objet: models.Model | None = None,
    avant: dict | None = None,
    apres: dict | None = None,
    adresse_ip: str | None = None,
) -> JournalAudit:
    """Écrit une entrée d'audit. `action` doit faire partie de `Action`.

    Appelé par les services métier (jamais depuis une vue directement), après le commit
    logique de l'action sensible.
    """
    if action not in Action.values:
        raise ValueError(f"Action d'audit inconnue : {action!r}")

    objet_type = None
    objet_id = ""
    if objet is not None:
        objet_type = ContentType.objects.get_for_model(type(objet))
        objet_id = str(objet.pk)

    return JournalAudit.objects.create(
        acteur=acteur,
        action=action,
        objet_type=objet_type,
        objet_id=objet_id,
        avant=avant,
        apres=apres,
        adresse_ip=adresse_ip,
    )
