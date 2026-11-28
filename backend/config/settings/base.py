"""Réglages communs à tous les environnements.

Argent : entiers FCFA (BigIntegerField), aucun flottant.
Temps : USE_TZ=True, TIME_ZONE="Africa/Douala", dates de collecte en DateField.
Secrets : via django-environ, jamais dans le dépôt.
"""

from pathlib import Path

import environ

# backend/config/settings/base.py -> backend/
BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env(
    DJANGO_DEBUG=(bool, False),
    DJANGO_SECRET_KEY=(str, "dev-insecure-change-me"),
    DJANGO_ALLOWED_HOSTS=(list, ["localhost", "127.0.0.1"]),
    SENTRY_DSN=(str, ""),
)

# Lecture d'un éventuel fichier .env à la racine du dépôt (dev local hors Docker).
environ.Env.read_env(BASE_DIR.parent / ".env")

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env("DJANGO_DEBUG")
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS")
#: Origines HTTPS de confiance pour le CSRF (requis derrière Caddy en prod/préprod),
#: ex. « https://pilote.ecocity.cm ». Vide en dev.
CSRF_TRUSTED_ORIGINS = env.list("DJANGO_CSRF_TRUSTED_ORIGINS", default=[])

# --- Applications -----------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",  # GeoDjango (PostGIS)
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "corsheaders",  # CORS pour les apps Capacitor (origine différente de l'API)
    "django_filters",
    "drf_spectacular",
    "simple_history",
    "django_celery_beat",
    "django_otp",  # 2FA (§11) : obligatoire pour administrateur/superviseur sur le web
    "django_otp.plugins.otp_totp",
]

# Applications métier EcoCity — ajoutées au fil des étapes.
# Étape 2 : le socle (core + comptes + audit + integrations + notifications).
LOCAL_APPS = [
    "apps.core",
    "apps.comptes",
    "apps.audit",
    "apps.integrations",
    "apps.notifications",
    # Référentiel (Étape 3)
    "apps.zones",
    "apps.clients",
    "apps.tarification",
    # Abonnements & planification (Étape 4)
    "apps.abonnements",
    "apps.planification",
    # Collectes terrain (Étape 5)
    "apps.collectes",
    # Paiements (Étape 6 : espèces ; Mobile Money à l'Étape 7)
    "apps.paiements",
    # Indicateurs du pilote (Étape 6)
    "apps.pilote",
    # Flotte (Étape 8 : tricycles, carburant, maintenance, pannes)
    "apps.flotte",
    # Réclamations (Étape 8 : contestation 24h / décision 48h / avoir)
    "apps.reclamations",
    # Rapports & agrégats (Étape 8)
    "apps.rapports",
    # Livraison de gaz (adossée à l'abonnement de collecte)
    "apps.gaz",
]

# Modèle utilisateur personnalisé : connexion par téléphone (E.164).
AUTH_USER_MODEL = "comptes.Utilisateur"

# Connexion web du back-office (gérants : administrateur / superviseur).
#: 2FA (TOTP) exigée des gérants ; activée en production.
EXIGER_2FA = False
OTP_TOTP_ISSUER = "EcoCity"

# Back-office servi sous /gestion/ ; la racine « / » est l'interface client (SPA, via Nginx).
LOGIN_URL = "/gestion/connexion/"
LOGIN_REDIRECT_URL = "/gestion/"
LOGOUT_REDIRECT_URL = "/gestion/connexion/"

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",  # avant CommonMiddleware (en-têtes CORS)
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",  # expose request.user.is_verified() (2FA)
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "simple_history.middleware.HistoryRequestMiddleware",
    # Back-office réservé aux gérants connectés (administrateur / superviseur).
    "apps.core.middleware.ExigerConnexionBackOffice",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.notifications.context_processors.cloche",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --- Base de données : PostgreSQL 16 + PostGIS 3 ----------------------------
DATABASES = {
    "default": {
        **env.db("DATABASE_URL", default="postgis://ecocity:ecocity@localhost:5432/ecocity"),
        "ENGINE": "django.contrib.gis.db.backends.postgis",
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --- Internationalisation ---------------------------------------------------
LANGUAGE_CODE = "fr-fr"
TIME_ZONE = "Africa/Douala"
USE_I18N = True
USE_TZ = True

# --- Fichiers statiques et médias ------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# --- Redis / Celery (4 files) ----------------------------------------------
REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_TASK_DEFAULT_QUEUE = "defaut"
CELERY_TASK_QUEUES_NAMES = ["critique", "notifications", "lourd", "defaut"]
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# Tâches périodiques (le DatabaseScheduler synchronise ces entrées en base au démarrage).
from celery.schedules import crontab  # noqa: E402

CELERY_BEAT_SCHEDULE = {
    "reconcilier-paiements": {
        "task": "apps.paiements.tasks.reconcilier_paiements",
        "schedule": 300.0,  # toutes les 5 minutes (§7.4)
    },
    "rapprochement-paiements-nocturne": {
        "task": "apps.paiements.tasks.rapprochement_nocturne_task",
        "schedule": crontab(hour=3, minute=0),  # chaque nuit à 3 h 00
    },
    "relances-abonnements-quotidiennes": {
        "task": "apps.abonnements.tasks.relances_quotidiennes",
        "schedule": crontab(hour=8, minute=0),  # J-5/J-2/J0 à 8 h 00 (§7.4)
    },
    "rapports-agregats-nocturnes": {
        "task": "apps.rapports.tasks.calculer_rapports_quotidiens",
        "schedule": crontab(hour=2, minute=0),  # agrégats de la veille à 2 h 00 (§8)
    },
    "rapports-decision-marge-mensuelle": {
        "task": "apps.rapports.tasks.decision_marge_negative_mensuelle",
        "schedule": crontab(day_of_month=1, hour=4, minute=0),  # zones en perte 2 mois de suite
    },
    "ordonner-tournees-lendemain": {
        "task": "apps.collectes.tasks.ordonner_tournees_du_lendemain",
        "schedule": crontab(hour=20, minute=0),  # ordre de passage v2, la veille à 20 h (§4)
    },
    "purger-photos-expirees": {
        "task": "apps.collectes.tasks.purger_photos_expirees",
        "schedule": crontab(day_of_week=0, hour=3, minute=30),  # purge photos, dimanche 3 h 30 (§9)
    },
}

# Charges imputées aux tournées pour la rentabilité (§8). Salaire journalier d'un collecteur.
SALAIRE_JOUR_COLLECTEUR = env.int("SALAIRE_JOUR_COLLECTEUR", default=0)

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.redis.RedisCache",
        "LOCATION": REDIS_URL,
    }
}

# --- API : DRF + JWT + OpenAPI ---------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.api.exception_handler",
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.CursorPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_FILTER_BACKENDS": ("django_filters.rest_framework.DjangoFilterBackend",),
}

#: Un changement de mot de passe révoque les jetons déjà émis.
SIMPLE_JWT = {"CHECK_REVOKE_TOKEN": True}

SPECTACULAR_SETTINGS = {
    "TITLE": "EcoCity API",
    "DESCRIPTION": "API de collecte de déchets à domicile (Douala).",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
}

# --- Stockage objet (MinIO/S3) ---------------------------------------------
# Activé au branchement des photos (Étape 3+). Variables prêtes dès maintenant.
AWS_STORAGE_BUCKET_NAME = env("S3_BUCKET", default="ecocity")
AWS_S3_ENDPOINT_URL = env("S3_ENDPOINT_URL", default="http://localhost:9000")
AWS_ACCESS_KEY_ID = env("S3_ACCESS_KEY", default="minioadmin")
AWS_SECRET_ACCESS_KEY = env("S3_SECRET_KEY", default="minioadmin")
AWS_S3_REGION_NAME = env("S3_REGION", default="us-east-1")

# --- Intégrations : ports + adaptateurs (§9) --------------------------------
# Nom logique -> chemin de la classe d'adaptateur. Défaut : simulateurs (aucun
# fournisseur réel, aucun argent réel). Les adaptateurs réels sont câblés à l'Étape 7.
INTEGRATIONS = {
    "paiement": "apps.integrations.simulateurs.SimulateurPaiement",
    "sms": "apps.integrations.simulateurs.SimulateurSMS",
    "code": "apps.integrations.simulateurs.SimulateurCode",
    "email": "apps.integrations.simulateurs.SimulateurEmail",
    "push": "apps.integrations.simulateurs.SimulateurPush",
    "itineraire": "apps.integrations.itineraire.ItineraireDeuxOpt",
}

# --- WhatsApp Cloud API (code de vérification du téléphone) ------------------
WHATSAPP_TOKEN = env("WHATSAPP_TOKEN", default="")
WHATSAPP_PHONE_NUMBER_ID = env("WHATSAPP_PHONE_NUMBER_ID", default="")
WHATSAPP_WABA_ID = env("WHATSAPP_WABA_ID", default="")
WHATSAPP_MODELE = env("WHATSAPP_MODELE", default="ecocity_code")
WHATSAPP_LANGUE = env("WHATSAPP_LANGUE", default="fr")
WHATSAPP_API_VERSION = env("WHATSAPP_API_VERSION", default="v26.0")
#: Plafond quotidien global d'envois (messages payants : protège d'un abus massif).
CODES_MAX_JOUR = env.int("CODES_MAX_JOUR", default=1000)

# --- CamPay (Mobile Money, Étape 7) ----------------------------------------
# Par défaut l'environnement DÉMO ; la prod renseigne l'URL réelle et bascule
# INTEGRATIONS["paiement"] vers l'adaptateur (voir prod.py). Un garde-fou
# (apps/integrations/checks.py) refuse le démarrage prod si l'URL de démo reste.
CAMPAY_BASE_URL = env("CAMPAY_BASE_URL", default="https://demo.campay.net/api")
CAMPAY_APP_USERNAME = env("CAMPAY_APP_USERNAME", default="")
CAMPAY_APP_PASSWORD = env("CAMPAY_APP_PASSWORD", default="")
CAMPAY_WEBHOOK_KEY = env("CAMPAY_WEBHOOK_KEY", default="")

# Expéditeur des e-mails (relances, confirmations). django-anymail route en prod.
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="EcoCity <no-reply@ecocity.cm>")

# --- Rétention des photos de preuve (§9) ------------------------------------
# Passé ce délai, la purge supprime le fichier du bucket et vide la clé en base.
RETENTION_PHOTOS_MOIS = env.int("RETENTION_PHOTOS_MOIS", default=12)

# --- Version-gating des apps mobiles (§9) -----------------------------------
# Le serveur est l'autorité : relever `version_minimale` coupe une version boguée sans
# republier l'app. `version_recommandee` déclenche un bandeau souple. URLs des stores par
# plateforme. Tout est surchargé par variables d'env en prod.
APPS_MOBILES = {
    "ecocity-personnel": {
        "version_minimale": env("APP_PERSONNEL_VERSION_MIN", default="1.0.0"),
        "version_recommandee": env("APP_PERSONNEL_VERSION_RECO", default="1.0.0"),
        "stores": {
            "android": env("APP_PERSONNEL_URL_ANDROID", default=""),
            "ios": env("APP_PERSONNEL_URL_IOS", default=""),
        },
    },
    "ecocity-client": {
        "version_minimale": env("APP_CLIENT_VERSION_MIN", default="1.0.0"),
        "version_recommandee": env("APP_CLIENT_VERSION_RECO", default="1.0.0"),
        "stores": {
            "android": env("APP_CLIENT_URL_ANDROID", default=""),
            "ios": env("APP_CLIENT_URL_IOS", default=""),
        },
    },
}

# --- CORS (apps Capacitor) --------------------------------------------------
# Origines autorisées à appeler l'API depuis un navigateur / une WebView Capacitor.
# En natif, Capacitor sert l'app depuis http(s)://localhost ou capacitor://localhost.
# Dev ouvre tout (voir dev.py) ; staging/prod listent les origines via l'environnement.
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CORS_ALLOW_CREDENTIALS = False  # l'API est sans cookie (JWT porté par l'en-tête)

# --- Divers -----------------------------------------------------------------
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
