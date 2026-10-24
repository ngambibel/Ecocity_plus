"""Gestionnaire du modèle Utilisateur : l'identifiant de connexion est le téléphone."""

from django.contrib.auth.models import BaseUserManager


class GestionnaireUtilisateur(BaseUserManager):
    """Crée les utilisateurs à partir du téléphone (pas d'« username » Django)."""

    use_in_migrations = True

    def _creer(self, telephone: str, password: str | None, **extra):
        if not telephone:
            raise ValueError("Le téléphone est obligatoire.")
        email = extra.pop("email", "")
        if email:
            email = self.normalize_email(email)
        utilisateur = self.model(telephone=telephone, email=email, **extra)
        utilisateur.set_password(password)
        utilisateur.full_clean(exclude=["password", "last_login"])
        utilisateur.save(using=self._db)
        return utilisateur

    def create_user(self, telephone: str, password: str | None = None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._creer(telephone, password, **extra)

    def create_superuser(self, telephone: str, password: str | None = None, **extra):
        from apps.comptes.models import Role

        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("role", Role.ADMINISTRATEUR)
        if extra["is_staff"] is not True or extra["is_superuser"] is not True:
            raise ValueError("Un superutilisateur doit avoir is_staff=True et is_superuser=True.")
        return self._creer(telephone, password, **extra)
