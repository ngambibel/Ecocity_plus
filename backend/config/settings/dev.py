"""Environnement de développement (Docker Compose local + simulateurs)."""

from .base import *  # noqa: F401,F403
from .base import INTEGRATIONS, env

DEBUG = True
ALLOWED_HOSTS = ["*"]

INSTALLED_APPS += ["drf_spectacular_sidecar"]  # noqa: F405

# En dev/tests, stockage statique simple : le manifeste (hash) n'existe qu'après
# `collectstatic` et casserait {% static %} sinon. La prod garde le manifeste.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}

# CORS ouvert en dev : l'app Personnel (Vite sur un autre port) et la WebView
# Capacitor appellent librement l'API locale.
CORS_ALLOW_ALL_ORIGINS = True

# Simulateurs de paiement / SMS / e-mail / push : aucun fournisseur réel en dev.
# (Les adaptateurs réels sont câblés à partir de l'Étape 7.)
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Push réel (FCM) en dev **uniquement** si un compte de service est fourni (sinon simulateur).
FCM_PROJECT_ID = env("FCM_PROJECT_ID", default="")
FCM_CREDENTIALS_FILE = env("FCM_CREDENTIALS_FILE", default="")
FCM_CREDENTIALS_JSON = env("FCM_CREDENTIALS_JSON", default="")
if FCM_CREDENTIALS_FILE or FCM_CREDENTIALS_JSON:
    INTEGRATIONS = {**INTEGRATIONS, "push": "apps.integrations.adaptateurs.fcm.AdaptateurFCM"}

# Sentry optionnel en dev.
SENTRY_DSN = env("SENTRY_DSN", default="")
