"""Platform administration: register and deactivate restaurants."""

from django import forms
from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import Restaurant


class RegisterRestaurantForm(forms.ModelForm):
    """Create a restaurant together with its first manager account."""

    manager_full_name = forms.CharField(label="yönetici adı soyadı", max_length=120)
    manager_username = forms.CharField(label="yönetici kullanıcı adı", max_length=150)
    manager_password = forms.CharField(label="yönetici parolası", widget=forms.PasswordInput)

    class Meta:
        model = Restaurant
        fields = ["name", "slug", "address", "phone", "delay_threshold_min"]

    def clean_manager_username(self):
        User = get_user_model()
        username = User.normalize_username(self.cleaned_data["manager_username"])
        User.username_validator(username)
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError("Bu kullanıcı adı kullanılıyor.")
        return username

    def clean_manager_password(self):
        password = self.cleaned_data["manager_password"]
        validate_password(password)
        return password


@admin.register(Restaurant)
class RestaurantAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "is_active", "created_at"]
    list_filter = ["is_active"]
    search_fields = ["name", "slug"]
    actions = None

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = RegisterRestaurantForm
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        fields = ["name", "slug", "address", "phone", "delay_threshold_min"]
        if obj is None:
            return [*fields, "manager_full_name", "manager_username", "manager_password"]
        return [*fields, "is_active"]

    def get_prepopulated_fields(self, request, obj=None):
        return {"slug": ["name"]} if obj is None else {}

    def save_model(self, request, obj, form, change):
        # The admin runs this view in one transaction: both rows or none.
        super().save_model(request, obj, form, change)
        if not change:
            User = get_user_model()
            User.objects.create_user(
                username=form.cleaned_data["manager_username"],
                password=form.cleaned_data["manager_password"],
                full_name=form.cleaned_data["manager_full_name"],
                restaurant=obj,
                role=User.Role.MANAGER,
            )

    def has_delete_permission(self, request, obj=None):
        return False  # Restaurants are deactivated, never deleted (FR-ADM-02).
