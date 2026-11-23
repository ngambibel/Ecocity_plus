"""Code de vérification par **WhatsApp Cloud API** (Meta), modèle de catégorie « authentication ».

Le code ne figure jamais dans les journaux ni dans les erreurs remontées. Un envoi accepté par
Meta n'est pas une preuve de remise : le numéro peut ne pas avoir WhatsApp.
"""

from __future__ import annotations

import logging
import re

import httpx
from django.conf import settings

from apps.integrations.ports import PasserelleCode, ResultatEnvoi

logger = logging.getLogger("ecocity.integrations.whatsapp")


class AdaptateurWhatsApp(PasserelleCode):
    def __init__(self, transport: httpx.BaseTransport | None = None):
        self._transport = transport  # injecté en test

    def _poster(self, chemin: str, corps: dict) -> ResultatEnvoi:
        url = f"https://graph.facebook.com/{settings.WHATSAPP_API_VERSION}/{chemin}"
        try:
            with httpx.Client(timeout=10, transport=self._transport) as c:
                r = c.post(url, json=corps, headers={"Authorization": f"Bearer {settings.WHATSAPP_TOKEN}"})
            d = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.error("WhatsApp injoignable : %s", type(exc).__name__)
            return ResultatEnvoi(accepte=False, erreur=type(exc).__name__)
        if not isinstance(d, dict):
            d = {}
        if r.status_code != 200:
            e = d.get("error") or {}
            detail = f"HTTP {r.status_code} code {e.get('code')} sous-code {e.get('error_subcode')} trace {e.get('fbtrace_id')}"
            logger.error("WhatsApp refuse : %s", detail)
            return ResultatEnvoi(accepte=False, erreur=f"{detail} — {str(e.get('message', ''))[:200]}")
        return ResultatEnvoi(accepte=True, brut=d)

    def envoyer_code(self, *, destinataire, code) -> ResultatEnvoi:
        if not (settings.WHATSAPP_TOKEN and settings.WHATSAPP_PHONE_NUMBER_ID):
            return ResultatEnvoi(accepte=False, erreur="WhatsApp non configuré.")
        parametre = [{"type": "text", "text": code}]
        res = self._poster(f"{settings.WHATSAPP_PHONE_NUMBER_ID}/messages", {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": re.sub(r"\D", "", destinataire),
            "type": "template",
            "template": {
                "name": settings.WHATSAPP_MODELE,
                "language": {"code": settings.WHATSAPP_LANGUE},
                "components": [
                    {"type": "body", "parameters": parametre},
                    {"type": "button", "sub_type": "url", "index": "0", "parameters": parametre},
                ],
            },
        })
        if not res.accepte:
            return res
        messages = res.brut.get("messages") or []
        if not messages or not messages[0].get("id"):
            return ResultatEnvoi(accepte=False, erreur="Réponse WhatsApp inattendue.")
        return ResultatEnvoi(accepte=True, identifiant_externe=messages[0]["id"])

    def creer_modele(self) -> ResultatEnvoi:
        """Crée le modèle d'authentification (bouton « copier le code »), soumis à Meta."""
        return self._poster(f"{settings.WHATSAPP_WABA_ID}/message_templates", {
            "name": settings.WHATSAPP_MODELE,
            "language": settings.WHATSAPP_LANGUE,
            "category": "authentication",
            "message_send_ttl_seconds": 600,
            "components": [
                {"type": "body", "add_security_recommendation": True},
                {"type": "footer", "code_expiration_minutes": 10},
                {"type": "buttons", "buttons": [{"type": "otp", "otp_type": "copy_code"}]},
            ],
        })
