"""Comptes : utilisateur à cinq rôles et appareils enregistrés (architecture §2, §11).

- L'identifiant de connexion est le **téléphone** (format E.164), unique.
- Cinq profils partagent la même base d'utilisateurs ; chacun ne voit que ses écrans
  (le filtrage par rôle est appliqué dans les selectors, pas ici).
- Un appareil est enregistré par utilisateur ; **au plus un actif** à la fois
  (règle « un appareil actif par collecteur », garantie en base).
"""

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models

from apps.comptes.managers import GestionnaireUtilisateur
from apps.core.models import ModeleBase

#: E.164 : « + » optionnel puis 8 à 15 chiffres (Cameroun : +237 6XXXXXXXX).
valider_e164 = RegexValidator(
    regex=r"^\+?[1-9]\d{7,14}$",
    message="Téléphone au format international (E.164), ex. +2376XXXXXXXX.",
)


class Role(models.TextChoices):
    """Les cinq profils du scénario (§2)."""

    ADMINISTRATEUR = "administrateur", "Administrateur"
    SUPERVISEUR = "superviseur", "Superviseur"
    AGENT = "agent", "Agent commercial"
    COLLECTEUR = "collecteur", "Collecteur"
    LIVREUR = "livreur", "Livreur de gaz"
    CLIENT = "client", "Client"


#: Rôles qui opèrent le back-office web et pour qui la 2FA est obligatoire (§11).
ROLES_WEB = frozenset({Role.ADMINISTRATEUR, Role.SUPERVISEUR})
#: Rôles de terrain sur l'app mobile Personnel.
ROLES_TERRAIN = frozenset({Role.AGENT, Role.COLLECTEUR, Role.SUPERVISEUR})


class Plateforme(models.TextChoices):
    ANDROID = "android", "Android"
    IOS = "ios", "iOS"
    WEB = "web", "Web"


class Utilisateur(ModeleBase, AbstractBaseUser, PermissionsMixin):
    """Compte du personnel ou client. Connexion par téléphone + mot de passe."""

    telephone = models.CharField(
        "téléphone", max_length=16, unique=True, validators=[valider_e164]
    )
    email = models.EmailField("e-mail", blank=True)
    nom = models.CharField("nom", max_length=120, blank=True)
    role = models.CharField("rôle", max_length=20, choices=Role.choices)
    #: Ville de rattachement (Étape 10). None = accès global (administrateur, super-user).
    #: Superviseur, agent, collecteur et client ne voient que les données de leur ville.
    ville = models.ForeignKey(
        "zones.Ville", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="personnel", verbose_name="ville",
    )

    #: Possession du numéro prouvée (code). Faux après auto-inscription : le lien compte↔client
    #: étant le téléphone, un compte non vérifié ne voit aucune donnée client.
    telephone_verifie = models.BooleanField("téléphone vérifié", default=True)

    is_active = models.BooleanField("actif", default=True)
    is_staff = models.BooleanField("accès admin Django", default=False)

    objects = GestionnaireUtilisateur()

    USERNAME_FIELD = "telephone"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = ["role"]

    class Meta:
        verbose_name = "utilisateur"
        verbose_name_plural = "utilisateurs"
        ordering = ["nom", "telephone"]

    def __str__(self) -> str:
        return f"{self.nom or self.telephone} ({self.get_role_display()})"

    @property
    def est_personnel_web(self) -> bool:
        """Administrateur ou superviseur : opère le back-office (2FA obligatoire)."""
        return self.role in ROLES_WEB

    @property
    def peut_voir_montants(self) -> bool:
        """Le collecteur ne voit jamais les montants (§2) — limite les arrangements."""
        return self.role != Role.COLLECTEUR


class Appareil(ModeleBase):
    """Appareil enregistré d'un utilisateur, porteur du jeton push FCM."""

    utilisateur = models.ForeignKey(
        Utilisateur, on_delete=models.CASCADE, related_name="appareils"
    )
    identifiant_appareil = models.CharField("identifiant appareil", max_length=255)
    jeton_fcm = models.CharField("jeton FCM", max_length=255, blank=True)
    plateforme = models.CharField(max_length=10, choices=Plateforme.choices)
    derniere_connexion = models.DateTimeField("dernière connexion", null=True, blank=True)
    actif = models.BooleanField(default=True)

    class Meta:
        verbose_name = "appareil"
        constraints = [
            # Un même appareil physique n'est enregistré qu'une fois par utilisateur.
            models.UniqueConstraint(
                fields=["utilisateur", "identifiant_appareil"],
                name="appareil_unique_par_utilisateur",
            ),
            # Au plus un appareil ACTIF par utilisateur (règle « un actif par collecteur »).
            models.UniqueConstraint(
                fields=["utilisateur"],
                condition=models.Q(actif=True),
                name="un_seul_appareil_actif_par_utilisateur",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_plateforme_display()} · {self.identifiant_appareil}"
