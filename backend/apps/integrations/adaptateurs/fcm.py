"""Adaptateur **Firebase Cloud Messaging** (push réel, API HTTP v1).

Implémente le port `PasserellePush`. Authentification par **compte de service** Google
(OAuth2, scope `firebase.messaging`) : fournir le JSON du compte de service via
`settings.FCM_CREDENTIALS_FILE` (chemin) **ou** `settings.FCM_CREDENTIALS_JSON` (contenu),
et l'identifiant de projet via `settings.FCM_PROJECT_ID`.

Un envoi qui échoue n'interrompt jamais le métier : on renvoie un `ResultatEnvoi(accepte=False)`
que `notifier()` trace sur le `Message`.
"""

from __future__ import annotations

import json

import httpx
from django.conf import settings

from apps.integrations.ports import PasserellePush, ResultatEnvoi

_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"


class AdaptateurFCM(PasserellePush):
    def __init__(self) -> None:
        self.project_id: str = getattr(settings, "FCM_PROJECT_ID", "")
        self._fichier: str = getattr(settings, "FCM_CREDENTIALS_FILE", "")
        self._json: str = getattr(settings, "FCM_CREDENTIALS_JSON", "")
        self._creds = None

    def _identifiants(self):
        # Import local : la dépendance google-auth n'est requise qu'en prod push.
        from google.oauth2 import service_account

        if self._json:
            info = json.loads(self._json)
            return service_account.Credentials.from_service_account_info(info, scopes=[_SCOPE])
        return service_account.Credentials.from_service_account_file(self._fichier, scopes=[_SCOPE])

    def _jeton_acces(self) -> str:
        from google.auth.transport.requests import Request

        if self._creds is None:
            self._creds = self._identifiants()
        if not self._creds.valid:
            self._creds.refresh(Request())
        return self._creds.token

    def envoyer(self, *, jeton_fcm, titre, corps, donnees=None) -> ResultatEnvoi:
        if not self.project_id:
            return ResultatEnvoi(accepte=False, erreur="FCM_PROJECT_ID absent.")
        url = f"https://fcm.googleapis.com/v1/projects/{self.project_id}/messages:send"
        message: dict = {
            "message": {
                "token": jeton_fcm,
                "notification": {"title": titre, "body": corps},
                "android": {"priority": "high"},
            }
        }
        if donnees:
            # FCM n'accepte que des valeurs string dans `data`.
            message["message"]["data"] = {str(k): str(v) for k, v in donnees.items()}

        try:
            jeton = self._jeton_acces()
            reponse = httpx.post(
                url, json=message, timeout=15,
                headers={"Authorization": f"Bearer {jeton}", "Content-Type": "application/json"},
            )
        except Exception as exc:  # réseau, identifiants, etc. : jamais bloquant
            return ResultatEnvoi(accepte=False, erreur=str(exc))

        if reponse.status_code == 200:
            corps_rep = reponse.json()
            return ResultatEnvoi(accepte=True, identifiant_externe=corps_rep.get("name", ""), brut=corps_rep)
        return ResultatEnvoi(
            accepte=False,
            erreur=f"FCM {reponse.status_code}: {reponse.text[:200]}",
            brut={"status": reponse.status_code},
        )
