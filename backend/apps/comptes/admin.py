from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from apps.comptes.models import Appareil, Utilisateur


@admin.register(Utilisateur)
class UtilisateurAdmin(UserAdmin):
    ordering = ["nom", "telephone"]
    list_display = ["telephone", "nom", "role", "ville", "telephone_verifie", "is_active", "is_staff"]
    list_filter = ["role", "ville", "is_active", "is_staff"]
    search_fields = ["telephone", "nom", "email"]
    list_select_related = ["ville"]
    actions = ["code_verification"]

    @admin.action(description="Générer un code de vérification du téléphone (24 h)")
    def code_verification(self, request, queryset):
        """Secours sans SMS : à dicter en appelant CE numéro ou en personne, jamais autrement."""
        from django.contrib import messages

        from apps.comptes.verification import generer_code_assiste

        if not self.has_change_permission(request):
            return
        for u in queryset.filter(role="client", telephone_verifie=False)[:20]:
            messages.warning(
                request,
                f"{u.telephone} : code {generer_code_assiste(u)} — à communiquer uniquement en "
                "appelant ce numéro ou en personne.",
            )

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
