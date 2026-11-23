"""Production. Garde-fous : HTTPS strict, pas d'URL de démo CamPay (câblé Étape 7)."""

from .base import *  # noqa: F401,F403
from .base import INTEGRATIONS, env

DEBUG = False
EXIGER_2FA = True

# En production, on branche les adaptateurs réels (le garde-fou apps/integrations/checks.py
# refuse le démarrage si l'URL CamPay de démo reste configurée). L'e-mail passe par le backend
# Django (django-anymail route vers le fournisseur). SMS et push (FCM) : adaptateurs réels à
# brancher ici dès qu'un compte fournisseur est disponible (simulateurs hérités d'ici là).
INTEGRATIONS = {
    **INTEGRATIONS,
    "paiement": "apps.integrations.adaptateurs.campay.AdaptateurCamPay",
    "code": "apps.integrations.adaptateurs.whatsapp.AdaptateurWhatsApp",
    "email": "apps.integrations.adaptateurs.email_django.AdaptateurEmailDjango",
    "push": "apps.integrations.adaptateurs.fcm.AdaptateurFCM",
}

# Firebase Cloud Messaging (push réel). Fournir l'ID de projet + le compte de service
# (chemin de fichier OU contenu JSON via variable d'environnement).
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")
FCM_CREDENTIALS_JSON = env("FCM_CREDENTIALS_JSON", default="")

# E-mail réel (relances, confirmations). Par défaut SMTP ; configurable par variables
# d'environnement. Mettre EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend
# pour désactiver l'envoi (les e-mails s'affichent alors dans les logs).
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.smtp.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)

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
