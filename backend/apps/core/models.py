"""Modèle de base du socle (architecture §2).

Tous les modèles métier héritent de `ModeleBase` :
- `id` : clé primaire UUID (non devinable, sûre à exposer dans les URLs/QR) ;
- `cree_le` / `modifie_le` : horodatage automatique en UTC (USE_TZ=True),
  affiché en heure de Douala.
"""

import uuid

from django.db import models


class ModeleBase(models.Model):
    """Classe mère abstraite : identité UUID et horodatage de création/modification."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    cree_le = models.DateTimeField("créé le", auto_now_add=True, db_index=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-cree_le"]
