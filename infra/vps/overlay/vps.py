"""Production VPS : complète config.settings.prod (PgBouncer, Redis séparés, durcissement)."""
from .prod import *  # noqa
from .prod import DATABASES, INTEGRATIONS, REST_FRAMEWORK, SECRET_KEY, SPECTACULAR_SETTINGS, env

if len(SECRET_KEY) < 50 or "insecure" in SECRET_KEY:
    raise RuntimeError("DJANGO_SECRET_KEY absente ou trop faible.")

# PgBouncer transaction : pas de curseur serveur ; connexions client persistantes (SCRAM couteux).
DATABASES["default"]["CONN_MAX_AGE"] = 300
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True

# Broker (noeviction, persistant) et cache (LRU) sur deux instances distinctes.
CELERY_RESULT_EXPIRES = 3600
CACHES = {"default": {"BACKEND": "django.core.cache.backends.redis.RedisCache",
                      "LOCATION": env("REDIS_CACHE_URL")}}

MEDIA_ROOT = "/data/media"
DATA_UPLOAD_MAX_MEMORY_SIZE = 12 * 1024 * 1024

# HSTS limite a l'hote : includeSubDomains/preload sont quasi irreversibles.
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + n} for n in (
        "UserAttributeSimilarityValidator", "MinimumLengthValidator",
        "CommonPasswordValidator", "NumericPasswordValidator")
]
# Verrouillage apres echecs repetes (web, admin et JWT).
AUTHENTICATION_BACKENDS = ["config.verrou.VerrouBackend", "django.contrib.auth.backends.ModelBackend"]

# Nginx ecrase X-Forwarded-For : un seul proxy de confiance.
REST_FRAMEWORK = {**REST_FRAMEWORK, "NUM_PROXIES": 1}
SPECTACULAR_SETTINGS = {**SPECTACULAR_SETTINGS,
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
    "SERVE_AUTHENTICATION": ["rest_framework.authentication.SessionAuthentication"]}

INTEGRATIONS = {**INTEGRATIONS, "sms": "config.sms_indisponible.SmsIndisponible"}
# Sans identifiants CamPay complets : refus propre, jamais de simulateur en production.
if not (env("CAMPAY_APP_USERNAME", default="") and env("CAMPAY_APP_PASSWORD", default="")
        and len(env("CAMPAY_WEBHOOK_KEY", default="")) >= 16):
    INTEGRATIONS = {**INTEGRATIONS, "paiement": "config.paiement_indisponible.PaiementIndisponible"}
if not env("EMAIL_HOST", default=""):
    EMAIL_BACKEND = "django.core.mail.backends.dummy.EmailBackend"

LOGGING = {"version": 1, "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"}}
