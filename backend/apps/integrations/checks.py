"""Garde-fous de configuration des intégrations (plan Étape 7, §8).

Refuse le démarrage en **production** si la passerelle de paiement pointe vers
l'environnement **démo** de CamPay : on ne branche jamais l'argent réel sur le bac à sable.
Le check tourne à chaque commande (migrate, check…) ; il est neutre en dev (DEBUG).
"""

from __future__ import annotations

from django.conf import settings
from django.core.checks import Error, register


@register()
def campay_pas_en_demo_en_prod(app_configs, **kwargs):
    if settings.DEBUG:
        return []
    paiement = getattr(settings, "INTEGRATIONS", {}).get("paiement", "")
    base = getattr(settings, "CAMPAY_BASE_URL", "")
    if "campay" in paiement.lower() and "demo" in base.lower():
        return [
            Error(
                "CamPay est en mode démo en production (CAMPAY_BASE_URL contient « demo »).",
                hint="Configurer l'URL de production CamPay, ou garder le simulateur hors prod.",
                id="paiements.E001",
            )
        ]
    return []
