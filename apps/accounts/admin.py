from django.contrib import admin
from django.contrib.auth.models import Group

from .forms import AdminUserForm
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

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = AdminUserForm
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        if obj is None:
            return [*AdminUserForm.Meta.fields, "password1", "password2"]
        return self.fields

    def get_readonly_fields(self, request, obj=None):
        return [] if obj is None else self.readonly_fields

    def has_delete_permission(self, request, obj=None):
        return False
