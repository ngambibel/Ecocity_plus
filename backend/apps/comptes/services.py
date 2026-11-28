"""Services métier des comptes (jamais de règle métier dans les vues)."""

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from apps.audit.models import Action
from apps.audit.services import journaliser
from apps.comptes.models import Appareil, Plateforme, Role, Utilisateur
from apps.core.dates import maintenant
from apps.core.exceptions import ErreurConflit, ErreurValidation


@transaction.atomic
def enregistrer_appareil(
    utilisateur: Utilisateur,
    *,
    identifiant_appareil: str,
    plateforme: str,
    jeton_fcm: str = "",
) -> Appareil:
    """Enregistre/active l'appareil courant et **désactive les autres** de l'utilisateur.

    Garantit la règle « un appareil actif par collecteur » : la connexion depuis un
    nouveau téléphone bascule l'appareil actif, sans jamais en laisser deux.
    """
    if plateforme not in Plateforme.values:
        raise ValueError(f"Plateforme inconnue : {plateforme!r}")

    # On désactive d'abord les autres pour ne pas heurter la contrainte d'unicité partielle.
    Appareil.objects.filter(utilisateur=utilisateur, actif=True).exclude(
        identifiant_appareil=identifiant_appareil
    ).update(actif=False)

    appareil, _ = Appareil.objects.update_or_create(
        utilisateur=utilisateur,
        identifiant_appareil=identifiant_appareil,
        defaults={
            "plateforme": plateforme,
            "jeton_fcm": jeton_fcm,
            "actif": True,
            "derniere_connexion": maintenant(),
        },
    )
    return appareil


@transaction.atomic
def creer_collecteur(
    *, ville, telephone: str, nom: str, mot_de_passe: str, acteur=None, adresse_ip=None
) -> Utilisateur:
    """Crée un compte collecteur rattaché à une ville (back-office gérant ou API agent).

    Le créateur fournit le mot de passe (pas de SMS/WhatsApp actifs). Le téléphone est
    l'identifiant de connexion, unique et au format E.164 (validé par le modèle). La ville
    est obligatoire : un collecteur sans ville ne verrait aucune donnée (cloisonnement).
    Journalise la création.
    """
    if ville is None:
        raise ErreurValidation("Une ville est obligatoire pour créer un collecteur.")
    telephone = (telephone or "").strip()
    nom = (nom or "").strip()
    if not telephone:
        raise ErreurValidation("Le téléphone du collecteur est obligatoire.")
    if not mot_de_passe:
        raise ErreurValidation("Un mot de passe est obligatoire.")
    if Utilisateur.objects.filter(telephone=telephone).exists():
        raise ErreurConflit("Un compte utilise déjà ce téléphone.")
    try:
        collecteur = Utilisateur.objects.create_user(
            telephone=telephone, password=mot_de_passe, role=Role.COLLECTEUR,
            nom=nom, ville=ville, telephone_verifie=True,
        )
    except ValidationError as exc:
        raise ErreurValidation("; ".join(f"{k} : {' '.join(v)}" for k, v in exc.message_dict.items())) from exc
    except IntegrityError as exc:
        raise ErreurConflit("Un compte utilise déjà ce téléphone.") from exc
    journaliser(
        acteur=acteur, action=Action.CREATION_UTILISATEUR, objet=collecteur,
        apres={"role": Role.COLLECTEUR.value, "ville": ville.code, "telephone": telephone},
        adresse_ip=adresse_ip,
    )
    return collecteur


@transaction.atomic
def creer_livreur(
    *, ville, telephone: str, nom: str, mot_de_passe: str, acteur=None, adresse_ip=None
) -> Utilisateur:
    """Crée un compte livreur de gaz rattaché à une ville (back-office gérant).

    Même règles que le collecteur (téléphone E.164 unique, mot de passe fourni, ville
    obligatoire pour le cloisonnement). Le livreur opère la PWA livreur (pas de 2FA : rôle
    terrain). Journalise la création.
    """
    if ville is None:
        raise ErreurValidation("Une ville est obligatoire pour créer un livreur.")
    telephone = (telephone or "").strip()
    nom = (nom or "").strip()
    if not telephone:
        raise ErreurValidation("Le téléphone du livreur est obligatoire.")
    if not mot_de_passe:
        raise ErreurValidation("Un mot de passe est obligatoire.")
    if Utilisateur.objects.filter(telephone=telephone).exists():
        raise ErreurConflit("Un compte utilise déjà ce téléphone.")
    try:
        livreur = Utilisateur.objects.create_user(
            telephone=telephone, password=mot_de_passe, role=Role.LIVREUR,
            nom=nom, ville=ville, telephone_verifie=True,
        )
    except ValidationError as exc:
        raise ErreurValidation("; ".join(f"{k} : {' '.join(v)}" for k, v in exc.message_dict.items())) from exc
    except IntegrityError as exc:
        raise ErreurConflit("Un compte utilise déjà ce téléphone.") from exc
    journaliser(
        acteur=acteur, action=Action.CREATION_UTILISATEUR, objet=livreur,
        apres={"role": Role.LIVREUR.value, "ville": ville.code, "telephone": telephone},
        adresse_ip=adresse_ip,
    )
    return livreur
