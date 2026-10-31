"""Adaptateur e-mail via le backend Django (compatible django-anymail en prod).

En dev, le backend est la console ; en prod, django-anymail route vers le fournisseur
configuré (Mailgun, SES, …) sans changer ce code — on reste derrière le port.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail

from apps.integrations.ports import PasserelleEmail, ResultatEnvoi


class AdaptateurEmailDjango(PasserelleEmail):
    def envoyer(self, *, destinataire, sujet, corps) -> ResultatEnvoi:
        expediteur = getattr(settings, "DEFAULT_FROM_EMAIL", "") or "EcoCity <no-reply@ecocity.cm>"
        try:
            envoyes = send_mail(sujet, corps, expediteur, [destinataire], fail_silently=False)
        except Exception as exc:  # noqa: BLE001 — normalisé en résultat d'envoi
            return ResultatEnvoi(accepte=False, erreur=str(exc))
        return ResultatEnvoi(accepte=bool(envoyes))
