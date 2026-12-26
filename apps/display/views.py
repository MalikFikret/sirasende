"""Display board for the TV in the restaurant. Opens with a secret key."""

from datetime import timedelta

from django.http import Http404
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.orders.models import OrderStatus
from apps.restaurants.models import DisplayScreen


def _find(key):
    screen = (
        DisplayScreen.objects.select_related("restaurant")
        .filter(access_key=key, is_active=True, restaurant__is_active=True)
        .first()
    )
    if screen is None:
        raise Http404
    return screen


def _columns(screen):
    """Only the numbers leave the database: no notes and no names (FR-DSP-03)."""
    rows = (
        screen.restaurant.orders.active()
        .filter(business_date=timezone.localdate())
        .values_list("status", "order_number")
    )
    columns = {OrderStatus.PREPARING: [], OrderStatus.READY: []}
    for status, number in rows:
        columns[status].append(number)
    return {"preparing": columns[OrderStatus.PREPARING], "ready": columns[OrderStatus.READY]}


@require_GET
@never_cache
def board(request, key):
    screen = _find(key)
    return render(request, "display/board.html", {"screen": screen, **_columns(screen)})


@require_GET
@never_cache
def board_numbers(request, key):
    screen = _find(key)
    now = timezone.now()
    if screen.last_seen_at is None or now - screen.last_seen_at > timedelta(seconds=30):
        DisplayScreen.objects.filter(pk=screen.pk).update(last_seen_at=now)
    return render(request, "display/_numbers.html", {"screen": screen, **_columns(screen)})
