"""Permissions DRF par rôle (architecture §5 : API découpée par rôle)."""

from rest_framework.permissions import BasePermission

from apps.comptes.models import Role


class _RolePermission(BasePermission):
    roles: frozenset = frozenset()

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.role in self.roles)


class EstCollecteur(_RolePermission):
    roles = frozenset({Role.COLLECTEUR})


class EstSuperviseur(_RolePermission):
    roles = frozenset({Role.SUPERVISEUR})


class EstAdminOuSuperviseur(_RolePermission):
    roles = frozenset({Role.ADMINISTRATEUR, Role.SUPERVISEUR})


class EstAgent(_RolePermission):
    roles = frozenset({Role.AGENT})


class EstClient(_RolePermission):
    roles = frozenset({Role.CLIENT})


class EstLivreur(_RolePermission):
    roles = frozenset({Role.LIVREUR})
