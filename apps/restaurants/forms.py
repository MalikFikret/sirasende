import re

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .models import DisplayScreen, Restaurant


class SettingsForm(forms.ModelForm):
    class Meta:
        model = Restaurant
        fields = ["name", "address", "phone", "delay_threshold_min"]

    def clean_phone(self):
        phone = self.cleaned_data["phone"]
        if phone and not re.fullmatch(r"[0-9+() -]{7,20}", phone):
            raise ValidationError(_("Geçerli bir telefon numarası girin."))
        return phone


class ScreenForm(forms.ModelForm):
    class Meta:
        model = DisplayScreen
        fields = ["name"]
