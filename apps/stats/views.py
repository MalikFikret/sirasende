from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.core.access import manager_required

from .forms import PeriodForm
from .services import StatisticsService


@manager_required
@require_GET
def statistics(request):
    form = PeriodForm(request.GET if "period" in request.GET else {"period": "today"})
    context = {"form": form, "selected": form.data.get("period")}
    if form.is_valid():
        start, end = form.date_range()
        service = StatisticsService(request.user.restaurant, start, end)
        context.update(
            start=start,
            end=end,
            counts=service.order_count(),
            avg_prep=service.avg_prep_minutes(),
            hours=service.orders_per_hour(),
            delayed=service.delayed_orders()[:20],
        )
    return render(request, "stats/statistics.html", context)
