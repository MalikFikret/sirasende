"""Access rules of the restaurant panel (roles and tenant isolation)."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import redirect, resolve_url
from django.utils.translation import gettext as _


def staff_required(view):
    """Allow only logged-in users of an active restaurant."""

    @login_required
    def check(request, *args, **kwargs):
        restaurant = request.user.restaurant
        if restaurant is None:  # The platform administrator works in /admin/.
            return redirect("admin:index")
        if not restaurant.is_active:
            logout(request)
            messages.error(request, _("Bu restoranın hesabı kapatılmış."))
            return redirect("accounts:login")
        return view(request, *args, **kwargs)

    @wraps(view)
    def wrapper(request, *args, **kwargs):
        is_htmx = request.headers.get("HX-Request") == "true"
        if is_htmx and not request.user.is_authenticated:
            # A normal redirect would put the login page inside the order board.
            return HttpResponse(status=401, headers={"HX-Redirect": resolve_url("accounts:login")})
        return check(request, *args, **kwargs)

    return wrapper


def manager_required(view):
    """Allow only managers; staff members get 403."""

    @wraps(view)
    @staff_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_manager:
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return wrapper
