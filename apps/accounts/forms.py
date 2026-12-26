from django import forms
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from . import throttle
from .models import User


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": _("Kullanıcı adı veya parola hatalı."),
        "inactive": _("Bu hesap kapalı."),
    }

    def clean(self):
        username = self.cleaned_data.get("username", "")
        if throttle.is_locked(username):
            raise ValidationError(
                _("Çok fazla hatalı deneme yapıldı. 15 dakika sonra tekrar deneyin."),
                code="locked",
            )
        try:
            data = super().clean()
        except ValidationError:
            throttle.record_failure(username)
            raise
        throttle.reset(username)
        return data

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if user.restaurant and not user.restaurant.is_active:
            raise ValidationError(_("Bu restoranın hesabı kapatılmış."), code="closed")


class StaffForm(BaseUserCreationForm):
    """New account in the manager's own restaurant."""

    class Meta:
        model = User
        fields = ["full_name", "username", "email", "role"]

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise ValidationError(_("Bu kullanıcı adı kullanılıyor."))
        return username

    def clean_email(self):
        return self.cleaned_data["email"] or None


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["full_name", "email"]

    def clean_email(self):
        return self.cleaned_data["email"] or None
