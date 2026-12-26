"""Statistics of one restaurant for a period. This service only reads data."""

from datetime import timedelta

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import ExtractHour

from apps.orders.models import OrderStatus


class StatisticsService:
    def __init__(self, restaurant, start, end):
        self.restaurant = restaurant
        self.orders = restaurant.orders.filter(business_date__range=(start, end))

    def _with_prep_time(self):
        return self.orders.filter(ready_at__isnull=False).annotate(
            prep_time=ExpressionWrapper(
                F("ready_at") - F("created_at"), output_field=DurationField()
            )
        )

    def order_count(self):
        return self.orders.aggregate(
            total=Count("pk"),
            completed=Count("pk", filter=Q(status=OrderStatus.COMPLETED)),
            cancelled=Count("pk", filter=Q(status=OrderStatus.CANCELLED)),
        )

    def avg_prep_minutes(self):
        """Average minutes from creation to ready, or None without data."""
        average = self._with_prep_time().aggregate(value=Avg("prep_time"))["value"]
        return None if average is None else round(average.total_seconds() / 60, 1)

    def orders_per_hour(self):
        """24 values, one for each hour of the local day."""
        rows = (
            self.orders.annotate(hour=ExtractHour("created_at"))
            .values("hour")
            .annotate(count=Count("pk"))
        )
        counts = {row["hour"]: row["count"] for row in rows}
        return [counts.get(hour, 0) for hour in range(24)]

    def delayed_orders(self):
        """Orders whose preparation took longer than the restaurant's limit."""
        limit = timedelta(minutes=self.restaurant.delay_threshold_min)
        return self._with_prep_time().filter(prep_time__gt=limit).order_by("-prep_time")
