"""Production. Garde-fous : HTTPS strict, pas d'URL de démo CamPay (câblé Étape 7)."""

from .base import *  # noqa: F401,F403
from .base import INTEGRATIONS, env

DEBUG = False

# En production, on branche les adaptateurs réels (le garde-fou apps/integrations/checks.py
# refuse le démarrage si l'URL CamPay de démo reste configurée). L'e-mail passe par le backend
# Django (django-anymail route vers le fournisseur). SMS et push (FCM) : adaptateurs réels à
# brancher ici dès qu'un compte fournisseur est disponible (simulateurs hérités d'ici là).
INTEGRATIONS = {
    **INTEGRATIONS,
    "paiement": "apps.integrations.adaptateurs.campay.AdaptateurCamPay",
    "email": "apps.integrations.adaptateurs.email_django.AdaptateurEmailDjango",
    "push": "apps.integrations.adaptateurs.fcm.AdaptateurFCM",
}

# Firebase Cloud Messaging (push réel). Fournir l'ID de projet + le compte de service
# (chemin de fichier OU contenu JSON via variable d'environnement).
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")
FCM_CREDENTIALS_JSON = env("FCM_CREDENTIALS_JSON", default="")

SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(dsn=SENTRY_DSN, environment="production", traces_sample_rate=0.1)
