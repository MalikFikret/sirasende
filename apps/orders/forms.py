"""Server-side validation of everything the panel sends."""

from django import forms
from django.utils.translation import gettext_lazy as _

from .models import OrderStatus


class NewOrderForm(forms.Form):
    note = forms.CharField(max_length=200, required=False)


class StatusForm(forms.Form):
    status = forms.ChoiceField(choices=OrderStatus.choices)


class SearchForm(forms.Form):
    q = forms.CharField(label=_("Sipariş numarası veya not"), max_length=200, required=False)
    date = forms.DateField(
        label=_("Tarih"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        input_formats=["%Y-%m-%d"],
    )
