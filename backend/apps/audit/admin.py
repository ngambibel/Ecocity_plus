from django.contrib import admin

from apps.audit.models import JournalAudit


@admin.register(JournalAudit)
class JournalAuditAdmin(admin.ModelAdmin):
    """Lecture seule : le journal ne se modifie pas depuis l'admin non plus."""

    list_display = ["cree_le", "action", "acteur", "objet_type", "objet_id", "adresse_ip"]
    list_filter = ["action", "cree_le"]
    search_fields = ["acteur__telephone", "objet_id"]
    date_hierarchy = "cree_le"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
