FROM python:3.12-slim-trixie
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DJANGO_SETTINGS_MODULE=config.settings.vps
RUN apt-get update && apt-get install -y --no-install-recommends binutils libproj-dev gdal-bin \
 && rm -rf /var/lib/apt/lists/* && useradd -u 10001 -m app && mkdir -p /data/media && chown -R app /data
WORKDIR /app
COPY --from=src pyproject.toml ./
COPY requirements.lock /tmp/lock.txt
RUN python -c "import tomllib;print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" >/tmp/r.txt \
 && pip install --no-cache-dir -r /tmp/r.txt -c /tmp/lock.txt && pip freeze >/requirements.lock
COPY --from=src . .
COPY overlay/vps.py config/settings/vps.py
COPY overlay/verrou.py overlay/paiement_indisponible.py overlay/sms_indisponible.py config/
RUN DJANGO_SECRET_KEY=$(python -c "print('b'*64)") REDIS_CACHE_URL=redis://x CAMPAY_BASE_URL=https://www.campay.net/api python manage.py collectstatic --noinput
USER app
CMD ["gunicorn","config.wsgi:application","--bind","0.0.0.0:8000","--worker-class","gthread","--workers","8","--threads","12","--backlog","8192","--keep-alive","75","--timeout","60","--max-requests","20000","--max-requests-jitter","2000","--no-control-socket","--worker-tmp-dir","/dev/shm"]
