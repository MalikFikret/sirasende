"""Error pages. They never show technical details to the user."""

import logging
import sys

from django.db import InterfaceError, OperationalError
from django.http import HttpResponse
from django.template.loader import render_to_string
from django.utils.translation import gettext as _

logger = logging.getLogger("sirasende.errors")


def _is_htmx(request):
    return request.headers.get("HX-Request") == "true"


def service_unavailable(request, exception):
    """503 page for a lost database connection."""
    reason = str(exception).strip().splitlines()[0] if str(exception).strip() else "-"
    logger.error(
        "database unavailable: %s %s -> 503, nothing was saved (%s: %s)",
        request.method,
        request.path,
        type(exception).__name__,
        reason,
    )
    text = _("Servis geçici olarak kullanılamıyor, hiçbir değişiklik kaydedilmedi.")
    if _is_htmx(request):
        response = HttpResponse(text, status=503, content_type="text/plain; charset=utf-8")
    else:
        # Rendered without the request: context processors would need the database.
        response = HttpResponse(render_to_string("errors/503.html"), status=503)
    response.headers["Retry-After"] = "10"
    return response


def page_not_found(request, exception):
    return HttpResponse(render_to_string("errors/404.html"), status=404)


def server_error(request):
    """Handler for every unexpected error; the stack trace goes only to the log."""
    exception = sys.exc_info()[1]
    if isinstance(exception, (OperationalError, InterfaceError)):
        return service_unavailable(request, exception)
    text = _("Beklenmeyen bir hata oluştu. Lütfen tekrar deneyin.")
    if _is_htmx(request):
        return HttpResponse(text, status=500, content_type="text/plain; charset=utf-8")
    return HttpResponse(render_to_string("errors/500.html"), status=500)
