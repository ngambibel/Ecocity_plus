from django.apps import AppConfig


class IntegrationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.integrations"
    verbose_name = "Intégrations"

    def ready(self):
        from apps.integrations import checks  # noqa: F401  (enregistre les system checks)
