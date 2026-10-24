"""Configuration Celery — 4 files de tâches (architecture §9).

Les tâches ne sont codées qu'à partir de l'Étape 2 ; ici on pose l'ossature
et les files : critique, notifications, lourd, defaut.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("ecocity")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self) -> None:
    print(f"Request: {self.request!r}")
