from datetime import timedelta

from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

MAX_DAYS = 366


class PeriodForm(forms.Form):
    """Fixed periods, or a custom range of dates."""

    PERIODS = [
        ("today", _("Bugün")),
        ("7", _("Son 7 gün")),
        ("30", _("Son 30 gün")),
        ("custom", _("Tarih aralığı")),
    ]
    period = forms.ChoiceField(choices=PERIODS)
    start = forms.DateField(required=False)
    end = forms.DateField(required=False)

    def clean(self):
        data = super().clean()
        if data.get("period") == "custom" and not self.errors:
            start, end = data.get("start"), data.get("end")
            if not start or not end:
                raise ValidationError(_("Başlangıç ve bitiş tarihini seçin."))
            if start > end:
                raise ValidationError(_("Başlangıç tarihi bitişten sonra olamaz."))
            if (end - start).days > MAX_DAYS:
                raise ValidationError(_("En fazla bir yıllık aralık seçilebilir."))
        return data

    def date_range(self):
        period = self.cleaned_data["period"]
        if period == "custom":
            return self.cleaned_data["start"], self.cleaned_data["end"]
        today = timezone.localdate()
        days = 1 if period == "today" else int(period)
        return today - timedelta(days=days - 1), today
