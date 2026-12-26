from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path
from django.views.generic import RedirectView

admin.site.site_header = "SıraSende"
admin.site.site_title = "SıraSende"
admin.site.index_title = "Platform yönetimi"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="orders:panel"), name="home"),
    path("healthz/", lambda request: HttpResponse("ok", content_type="text/plain")),
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.urls")),
    path("panel/", include("apps.restaurants.urls")),
    path("panel/stats/", include("apps.stats.urls")),
    path("panel/", include("apps.orders.urls")),
    path("t/", include("apps.tracking.urls")),
    path("screen/", include("apps.display.urls")),
]

handler404 = "apps.core.views.page_not_found"
handler500 = "apps.core.views.server_error"
