# Image du service web et des workers Celery.
# Python 3.12 (Django 5.2 LTS) + librairies GEOS/GDAL/PROJ pour GeoDjango.
#
# NOTE environnement : la machine de dev est derrière un proxy qui intercepte TLS
# et plafonne le débit. D'où : retries apt, et pip qui fait confiance à PyPI
# (le conteneur n'a pas le certificat racine de l'entreprise). Inoffensif en CI/prod.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=config.settings.dev

# Dépendances système GeoDjango (jeu minimal recommandé par Django pour Debian).
RUN apt-get update -o Acquire::Retries=5 \
    && apt-get install -y --no-install-recommends -o Acquire::Retries=5 \
        binutils libproj-dev gdal-bin curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Dépendances Python (couche cache séparée du code).
COPY pyproject.toml ./
RUN pip install --no-cache-dir --timeout 120 --retries 5 \
        --trusted-host pypi.org --trusted-host files.pythonhosted.org --trusted-host pypi.python.org \
        --upgrade pip \
 && pip install --no-cache-dir --timeout 120 --retries 5 \
        --trusted-host pypi.org --trusted-host files.pythonhosted.org --trusted-host pypi.python.org \
        ".[dev]"

COPY . .

EXPOSE 8000

# Par défaut : serveur de dev. docker-compose surcharge la commande par service.
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
