"""Exceptions métier du socle.

La couche services lève ces exceptions ; les vues/API les traduisent en réponses
(400/403/404/409…). On ne lève jamais une `Exception` nue dans le métier, et on ne
met jamais de règle métier dans une vue.
"""


class ErreurMetier(Exception):
    """Base de toutes les erreurs métier EcoCity.

    `code` sert au mapping HTTP et aux messages traduisibles côté interface.
    """

    code = "erreur_metier"
    message_defaut = "Une erreur métier est survenue."

    def __init__(self, message: str | None = None, *, code: str | None = None):
        self.message = message or self.message_defaut
        if code:
            self.code = code
        super().__init__(self.message)


class ErreurValidation(ErreurMetier):
    """Donnée invalide (hors contrainte de base de données). → 400."""

    code = "validation"
    message_defaut = "Donnée invalide."


class ErreurAutorisation(ErreurMetier):
    """Action interdite pour le rôle/propriétaire courant. → 403."""

    code = "autorisation"
    message_defaut = "Action non autorisée."


class ErreurIntrouvable(ErreurMetier):
    """Ressource inexistante ou invisible pour l'acteur. → 404."""

    code = "introuvable"
    message_defaut = "Ressource introuvable."


class ErreurConflit(ErreurMetier):
    """Conflit d'état : doublon, chevauchement, transition impossible. → 409."""

    code = "conflit"
    message_defaut = "Conflit avec l'état actuel."
