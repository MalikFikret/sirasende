"""Public customer pages. The random token in the link is the only key."""

from django.http import HttpResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from apps.orders.models import Order

STOP_POLLING = 286  # HTMX stops polling when it receives this status code.


def _find(token):
    return Order.objects.select_related("restaurant").filter(tracking_token=token).first()


def _not_found():
    # The same neutral page for every unknown token.
    return HttpResponse(render_to_string("tracking/not_found.html"), status=404)


@require_GET
@never_cache
def order_page(request, token):
    order = _find(token)
    if order is None:
        return _not_found()
    if order.is_expired:
        return render(request, "tracking/closed.html")
    return render(request, "tracking/order.html", {"order": order})


@require_GET
@never_cache
def order_status(request, token):
    order = _find(token)
    if order is None:
        return _not_found()
    # A ready order can still go back to preparing (undo), so only a closed order is final.
    finished = order.is_expired or not order.is_active
    return render(
        request,
        "tracking/_status.html",
        {"order": order},
        status=STOP_POLLING if finished else 200,
    )
