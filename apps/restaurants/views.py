from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.core.access import manager_required

from .forms import ScreenForm, SettingsForm
from .models import Restaurant


@manager_required
def restaurant_settings(request):
    # A fresh copy, so that invalid input never appears in the page header.
    restaurant = Restaurant.objects.get(pk=request.user.restaurant_id)
    form = SettingsForm(request.POST or None, instance=restaurant)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Ayarlar kaydedildi."))
        return redirect("restaurants:settings")
    return render(request, "restaurants/settings.html", {"form": form})


@manager_required
def screens(request):
    restaurant = request.user.restaurant
    form = ScreenForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        screen = form.save(commit=False)
        screen.restaurant = restaurant
        screen.save()
        messages.success(request, _("Ekran eklendi."))
        return redirect("restaurants:screens")
    rows = [
        {
            "screen": screen,
            "url": request.build_absolute_uri(reverse("display:board", args=[screen.access_key])),
        }
        for screen in restaurant.screens.all()
    ]
    return render(request, "restaurants/screens.html", {"form": form, "rows": rows})


@manager_required
@require_POST
def screen_toggle(request, pk):
    screen = get_object_or_404(request.user.restaurant.screens, pk=pk)
    screen.is_active = not screen.is_active
    screen.save(update_fields=["is_active"])
    return redirect("restaurants:screens")


@manager_required
@require_POST
def screen_new_key(request, pk):
    screen = get_object_or_404(request.user.restaurant.screens, pk=pk)
    screen.regenerate_key()
    messages.success(request, _("Yeni bağlantı oluşturuldu. Eski bağlantı artık çalışmaz."))
    return redirect("restaurants:screens")
