"""Cloisonnement des données par ville (Étape 10).

Socle de scoping réutilisé par toutes les vues back-office et les endpoints superviseur/agent.
Règle (validée) :

- **Administrateur** et **super-user Django** : accès **global** (toutes les villes).
- **Superviseur, agent, collecteur, client** : ne voient que **leur** ville (`Utilisateur.ville`).
- Un membre du personnel **sans ville** (mal configuré) ne voit **rien** — jamais tout.

Le cloisonnement est garanti **côté serveur** : on filtre les querysets par le chemin ORM
qui mène à `zones.Ville` (voir la table des chemins dans le plan d'Étape 10). Un accès direct
par `pk` à un objet d'une autre ville est refusé par `assert_meme_ville` (404 : l'objet est
« invisible » pour l'acteur, ce qui évite de révéler l'existence des données d'une autre ville).
"""

from __future__ import annotations

from django.http import Http404

from apps.comptes.models import Role


def acces_global(user) -> bool:
    """Vrai si `user` voit toutes les villes.

    Accès global : super-user Django, rôle administrateur, **ou** requête non authentifiée.
    Ce dernier cas correspond au back-office dont l'authentification n'est pas encore branchée
    (`apps.core.backoffice.acteur_courant`) : il reste « ouvert » tant que l'écran Connexion web
    n'est pas posé. Les endpoints API, eux, exigent une authentification (permissions DRF), donc
    `user` y est toujours un compte réel et le cloisonnement par ville s'applique pleinement.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return True
    return bool(getattr(user, "is_superuser", False) or getattr(user, "role", None) == Role.ADMINISTRATEUR)


def ville_de(user):
    """Ville de rattachement de l'acteur, ou None s'il a un accès global."""
    if acces_global(user):
        return None
    return getattr(user, "ville", None)


def restreindre(qs, user, *, chemin: str = "ville"):
    """Restreint `qs` à la ville de `user`.

    - Accès global (administrateur/super-user) → `qs` inchangé.
    - Acteur rattaché à une ville → `qs.filter(<chemin>=sa ville)`.
    - Acteur sans ville (staff mal configuré) → `qs.none()` (ne voit rien plutôt que tout).

    `chemin` est le chemin ORM vers la FK `ville` depuis le modèle du queryset
    (ex. `"ville"`, `"client__ville"`, `"zone__ville"`, `"tournee__zone__ville"`).
    """
    if acces_global(user):
        return qs
    ville = getattr(user, "ville", None)
    if ville is None:
        return qs.none()
    return qs.filter(**{chemin: ville})


def assert_meme_ville(user, objet, *, chemin: str = "ville") -> None:
    """Vérifie qu'un objet récupéré par `pk` appartient à la ville de l'acteur.

    Lève `Http404` si l'objet est dans une autre ville — l'objet est « invisible » pour l'acteur
    (évite de révéler l'existence des données d'une autre ville). `Http404` est géré aussi bien
    par les vues back-office que par DRF (→ 404). Sans effet pour un acteur à accès global.
    `chemin` est le chemin d'attributs (points) vers la ville de l'objet
    (ex. `"ville"`, `"client.ville"`, `"zone.ville"`).
    """
    if acces_global(user):
        return
    ville = getattr(user, "ville", None)
    cible = objet
    for partie in chemin.split("."):
        cible = getattr(cible, partie, None)
        if cible is None:
            break
    if ville is None or cible is None or cible.pk != ville.pk:
        raise Http404("Ressource introuvable.")
