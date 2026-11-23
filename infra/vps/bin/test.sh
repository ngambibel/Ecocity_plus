#!/bin/bash
docker rm -f tpg tr >/dev/null 2>&1; docker network create t >/dev/null 2>&1
docker run -d --rm --name tpg --network t -e POSTGRES_USER=e -e POSTGRES_PASSWORD=e -e POSTGRES_DB=e postgis/postgis:16-3.4 >/dev/null; docker run -d --rm --name tr --network t redis:7-alpine >/dev/null; sleep 25
docker run --rm --network t -u 0 -v /opt/ecocity/app/backend:/app -e DJANGO_SETTINGS_MODULE=config.settings.dev -e DATABASE_URL=postgis://e:e@tpg/e -e REDIS_URL=redis://tr:6379/0 ecocity-test sh -c "pip install -q pytest pytest-django factory-boy time-machine ruff 2>&1 | grep -i error; python manage.py makemigrations $MM 2>&1 | grep -v W0; ruff check --no-cache . | tail -15; pytest -q -p no:cacheprovider --create-db 2>&1 | tail -60"
docker stop tpg tr >/dev/null; docker network rm t >/dev/null
