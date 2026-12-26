from django.db import InterfaceError, OperationalError

from .views import service_unavailable


class DatabaseUnavailableMiddleware:
    """Graceful degradation: answer with a clear 503 page when PostgreSQL is down.

    Open transactions are rolled back by transaction.atomic() before the
    exception arrives here, so no partial record can stay in the database.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (OperationalError, InterfaceError)):
            return service_unavailable(request, exception)
        return None


class ContentSecurityPolicyMiddleware:
    """Second barrier against XSS: the browser runs only our own script files."""

    POLICY = "; ".join(
        [
            "default-src 'self'",
            "script-src 'self'",
            "style-src 'self'",
            "img-src 'self' data:",
            "object-src 'none'",
            "base-uri 'none'",
            "form-action 'self'",
            "frame-ancestors 'none'",
        ]
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", self.POLICY)
        return response
