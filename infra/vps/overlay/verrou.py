"""Anti-force brute : 8 echecs par (telephone, IP), 50 par telephone, sur 15 min."""
import hashlib

from django.contrib.auth.signals import user_logged_in, user_login_failed
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.dispatch import receiver

TTL = 900


def _cles(request, tel):
    ip = request.META.get("HTTP_X_FORWARDED_FOR", request.META.get("REMOTE_ADDR", "")) if request else ""
    h = lambda s: hashlib.sha256(s.encode()).hexdigest()[:32]  # noqa: E731
    return (("verrou:" + h(f"{tel}|{ip}"), 8), ("verrou:" + h(str(tel)), 50))


def _tel(d):
    return str(d.get("username") or d.get("telephone") or "").strip()


class VerrouBackend:
    def authenticate(self, request, username=None, password=None, **kw):
        tel = _tel({"username": username, **kw})
        if tel and any((cache.get(c) or 0) >= n for c, n in _cles(request, tel)):
            raise PermissionDenied("Trop de tentatives.")
        return None

    def get_user(self, pk):
        return None


@receiver(user_login_failed)
def _echec(sender, credentials, request=None, **kw):
    tel = _tel(credentials)
    if tel:
        for c, _ in _cles(request, tel):
            cache.add(c, 0, TTL)
            try:
                cache.incr(c)
            except ValueError:
                pass


@receiver(user_logged_in)
def _succes(sender, request, user, **kw):
    cache.delete(_cles(request, user.telephone)[0][0])
