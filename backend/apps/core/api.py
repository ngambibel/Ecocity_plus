"""Intégration des erreurs métier dans l'API (architecture §5).

Format d'erreur unique `{code, message}` avec des codes métier stables. Le handler
traduit les `ErreurMetier` levées par les services en réponses HTTP cohérentes.
"""

from rest_framework.views import exception_handler as handler_defaut

from apps.core.exceptions import (
    ErreurAutorisation,
    ErreurConflit,
    ErreurIntrouvable,
    ErreurMetier,
    ErreurValidation,
)

_STATUT = {
    ErreurValidation: 400,
    ErreurAutorisation: 403,
    ErreurIntrouvable: 404,
    ErreurConflit: 409,
}


def exception_handler(exc, context):
    """Traduit une `ErreurMetier` en réponse `{code, message}` ; délègue le reste à DRF."""
    if isinstance(exc, ErreurMetier):
        from rest_framework.response import Response

        statut = next((s for cls, s in _STATUT.items() if isinstance(exc, cls)), 400)
        return Response({"code": exc.code, "message": exc.message}, status=statut)
    return handler_defaut(exc, context)
