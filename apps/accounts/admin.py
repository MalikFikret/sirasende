from django.contrib import admin
from django.contrib.auth.models import Group

from .models import User

admin.site.unregister(Group)  # Roles are a field of User; groups are not used.


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """Overview for the platform administrator. Passwords are never shown."""

    list_display = ["username", "full_name", "restaurant", "role", "is_active", "last_login"]
    list_filter = ["role", "is_active", "restaurant"]
    search_fields = ["username", "full_name"]
    fields = ["username", "full_name", "email", "restaurant", "role", "is_active"]
    readonly_fields = ["username", "restaurant"]
    actions = None

    def has_add_permission(self, request):
        return False  # Managers are created with their restaurant, staff by managers.

    def has_delete_permission(self, request, obj=None):
        return False
