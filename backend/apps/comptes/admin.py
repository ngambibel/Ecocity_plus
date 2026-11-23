from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.comptes.models import Appareil, Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    ordering = ["nom", "telephone"]
    list_display = ["telephone", "nom", "role", "ville", "is_active", "is_staff"]
    list_filter = ["role", "ville", "is_active", "is_staff"]
    search_fields = ["telephone", "nom", "email"]
    list_select_related = ["ville"]
    fieldsets = (
        (None, {"fields": ("telephone", "password")}),
        ("Identité", {"fields": ("nom", "email", "role", "ville")}),
        ("Droits", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login",)}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("telephone", "nom", "role", "ville", "password1", "password2"),
            },
        ),
    )


@admin.register(Appareil)
class AppareilAdmin(admin.ModelAdmin):
    list_display = ["utilisateur", "plateforme", "identifiant_appareil", "actif", "derniere_connexion"]
    list_filter = ["plateforme", "actif"]
    search_fields = ["utilisateur__telephone", "identifiant_appareil"]
