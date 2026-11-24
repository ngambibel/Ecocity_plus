"""Dépendances d'exécution importées tardivement : leur absence ne se voyait pas au démarrage."""


def test_transport_google_auth_disponible():
    from google.auth.transport.requests import Request

    assert Request()


def test_transport_redis_de_celery_disponible():
    import kombu.transport.redis  # noqa: F401
