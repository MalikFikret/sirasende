import logging

from django.core.paginator import Paginator
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET, require_POST

from apps.core.access import staff_required
from apps.core.qr import qr_data_uri

from .forms import NewOrderForm, SearchForm, StatusForm
from .models import InvalidTransitionError, Order, OrderStatus

logger = logging.getLogger("sirasende.orders")


def _board(request):
    """Render the two columns of active orders."""
    orders = list(request.user.restaurant.orders.active().select_related("restaurant"))
    context = {
        "preparing": [order for order in orders if order.status == OrderStatus.PREPARING],
        "ready": [order for order in orders if order.status == OrderStatus.READY],
    }
    return render(request, "orders/_board.html", context)


def _error_text(form):
    return " ".join(error for errors in form.errors.values() for error in errors)


@staff_required
@require_GET
def panel(request):
    return render(request, "orders/panel.html")


@staff_required
@require_GET
def active_orders(request):
    return _board(request)


@staff_required
@require_POST
def new_order(request):
    form = NewOrderForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest(_error_text(form))
    order = Order.objects.place(request.user.restaurant, request.user, form.cleaned_data["note"])
    logger.info("order created: order_id=%s user_id=%s", order.pk, request.user.pk)
    response = _ticket(request, order)
    response["HX-Trigger"] = "ordersChanged"
    return response


def _ticket(request, order):
    url = order.tracking_url(request)
    context = {"order": order, "url": url, "qr": qr_data_uri(url)}
    return render(request, "orders/_ticket.html", context)


@staff_required
@require_GET
def ticket(request, pk):
    """Show the QR code of an active order again (FR-ORD-10)."""
    order = get_object_or_404(request.user.restaurant.orders.active(), pk=pk)
    return _ticket(request, order)


@staff_required
@require_POST
def change_status(request, pk):
    # Filtering by restaurant gives 404 for the orders of other restaurants.
    order = get_object_or_404(request.user.restaurant.orders, pk=pk)
    form = StatusForm(request.POST)
    if not form.is_valid():
        return HttpResponseBadRequest(_("Geçersiz durum."))
    try:
        order.change_status(form.cleaned_data["status"], request.user)
    except InvalidTransitionError as error:
        return HttpResponseBadRequest(str(error))
    logger.info(
        "status changed: order_id=%s to=%s user_id=%s", order.pk, order.status, request.user.pk
    )
    return _board(request)


@staff_required
@require_GET
def history(request):
    form = SearchForm(request.GET)
    orders = Order.objects.none()
    if form.is_valid():
        orders = request.user.restaurant.orders.search(
            form.cleaned_data["q"], form.cleaned_data["date"]
        ).prefetch_related("history__changed_by")
    page = Paginator(orders, 25).get_page(request.GET.get("page"))
    context = {"form": form, "page": page, "q": form.data.get("q", "")}
    return render(request, "orders/history.html", context)
