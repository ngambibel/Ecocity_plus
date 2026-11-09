"""Version-gating des apps mobiles (§9).

Le serveur est l'autorité sur les versions **minimale** (blocage dur : en-dessous, l'app
doit se mettre à jour avant de continuer) et **recommandée** (invitation souple : bandeau
non bloquant). L'app envoie son identifiant, sa plateforme et sa version installée ; le
serveur répond quoi faire. Aucune règle n'est codée en dur côté app : on peut relever le
plancher sans republier l'app (utile pour couper une version boguée).

La configuration vit dans `settings.APPS_MOBILES` (surchargée par variables d'env en prod).
"""

from __future__ import annotations

Version = tuple[int, int, int]


def analyser_version(texte: str | None) -> Version | None:
    """« 1.2.3 » → (1, 2, 3). Tolère « 1.2 » et « 1 ». Retourne None si illisible."""
    if not texte:
        return None
    morceaux = str(texte).strip().split(".")
    if len(morceaux) > 3:
        return None
    try:
        nombres = [int(m) for m in morceaux]
    except ValueError:
        return None
    if any(n < 0 for n in nombres):
        return None
    while len(nombres) < 3:
        nombres.append(0)
    return (nombres[0], nombres[1], nombres[2])


def _fmt(v: Version) -> str:
    return ".".join(str(n) for n in v)


def evaluer_version(*, app: str, plateforme: str, version_installee: str | None, config: dict) -> dict:
    """Décide l'action pour une app donnée. Lève KeyError si l'app est inconnue.

    - `obligatoire=True` : version installée illisible ou < minimale → blocage dur.
    - `recommandee=True` : minimale ≤ installée < recommandée → bandeau souple.
    - `a_jour=True` : installée ≥ recommandée.
    """
    reglage = config[app]
    minimale = analyser_version(reglage.get("version_minimale")) or (0, 0, 0)
    recommandee = analyser_version(reglage.get("version_recommandee")) or minimale
    installee = analyser_version(version_installee)
    url_maj = (reglage.get("stores") or {}).get(plateforme, "") or ""

    if installee is None or installee < minimale:
        return {
            "app": app,
            "plateforme": plateforme,
            "version_installee": version_installee,
            "version_minimale": _fmt(minimale),
            "version_recommandee": _fmt(recommandee),
            "obligatoire": True,
            "recommandee": False,
            "a_jour": False,
            "message": "Une mise à jour est nécessaire pour continuer à utiliser l'application.",
            "url_maj": url_maj,
        }

    if installee < recommandee:
        return {
            "app": app,
            "plateforme": plateforme,
            "version_installee": version_installee,
            "version_minimale": _fmt(minimale),
            "version_recommandee": _fmt(recommandee),
            "obligatoire": False,
            "recommandee": True,
            "a_jour": False,
            "message": "Une nouvelle version est disponible.",
            "url_maj": url_maj,
        }

    return {
        "app": app,
        "plateforme": plateforme,
        "version_installee": version_installee,
        "version_minimale": _fmt(minimale),
        "version_recommandee": _fmt(recommandee),
        "obligatoire": False,
        "recommandee": False,
        "a_jour": True,
        "message": "Application à jour.",
        "url_maj": url_maj,
    }
