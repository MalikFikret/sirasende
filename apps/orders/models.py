from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.tokens import generate_token
from apps.restaurants.models import Restaurant

UNDO_WINDOW = timedelta(minutes=2)
PUBLIC_LIFETIME = timedelta(hours=24)


class OrderStatus(models.TextChoices):
    PREPARING = "PREPARING", _("Hazırlanıyor")
    READY = "READY", _("Hazır")
    COMPLETED = "COMPLETED", _("Teslim edildi")
    CANCELLED = "CANCELLED", _("İptal edildi")


# The state machine of the System Design Report (Section 5.1).
TRANSITIONS = {
    OrderStatus.PREPARING: {OrderStatus.READY, OrderStatus.CANCELLED},
    OrderStatus.READY: {OrderStatus.COMPLETED, OrderStatus.CANCELLED, OrderStatus.PREPARING},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}


class InvalidTransitionError(Exception):
    """The requested status change is not allowed."""


class OrderQuerySet(models.QuerySet):
    def active(self):
        """Open orders of the last 24 hours, oldest first."""
        return self.filter(
            status__in=[OrderStatus.PREPARING, OrderStatus.READY],
            created_at__gte=timezone.now() - PUBLIC_LIFETIME,
        ).order_by("created_at", "pk")

    def search(self, text="", date=None):
        """Find orders by number or by note text.

        The ORM sends the text as a query parameter, never as part of the SQL.
        """
        orders = self
        if date:
            orders = orders.filter(business_date=date)
        if text.isdecimal() and len(text) <= 6:
            orders = orders.filter(order_number=int(text))
        elif text:
            orders = orders.filter(note__icontains=text)
        return orders.order_by("-created_at", "-pk")


class OrderManager(models.Manager.from_queryset(OrderQuerySet)):
    @transaction.atomic
    def place(self, restaurant, user, note=""):
        """Create an order and its first history row: both are saved, or none."""
        now = timezone.now()
        business_date = timezone.localdate(now)
        order = self.create(
            restaurant=restaurant,
            created_by=user,
            order_number=restaurant.next_order_number(business_date),
            business_date=business_date,
            note=note or None,
            created_at=now,
        )
        order.history.create(changed_by=user, to_status=order.status, changed_at=now)
        return order


class Order(models.Model):
    restaurant = models.ForeignKey(Restaurant, on_delete=models.PROTECT, related_name="orders")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,  # A deleted account leaves no personal data behind.
        related_name="orders",
        null=True,
    )
    order_number = models.PositiveIntegerField()
    business_date = models.DateField()
    status = models.CharField(
        max_length=10, choices=OrderStatus.choices, default=OrderStatus.PREPARING
    )
    tracking_token = models.CharField(max_length=64, default=generate_token, editable=False)
    note = models.CharField(max_length=200, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    ready_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    objects = OrderManager()

    class Meta:
        db_table = "customer_order"
        constraints = [
            models.UniqueConstraint(
                fields=["restaurant", "business_date", "order_number"], name="uq_order_number"
            ),
            models.UniqueConstraint(fields=["tracking_token"], name="uq_tracking_token"),
            models.CheckConstraint(
                condition=models.Q(status__in=OrderStatus.values), name="ck_status"
            ),
            models.CheckConstraint(
                condition=models.Q(order_number__gt=0), name="ck_order_number_positive"
            ),
        ]
        indexes = [
            models.Index(fields=["restaurant", "business_date", "status"], name="ix_order_active"),
            models.Index(fields=["restaurant", "created_at"], name="ix_order_created"),
        ]

    def __str__(self):
        return f"#{self.order_number} ({self.business_date})"

    @transaction.atomic
    def change_status(self, new_status, user):
        """Apply one allowed transition and record it in the history."""
        # Lock the row and read the current state, not the one the browser saw.
        current = Order.objects.select_for_update().get(pk=self.pk)
        now = timezone.now()
        if new_status not in TRANSITIONS[current.status]:
            raise InvalidTransitionError(_("Bu durum değişikliğine izin verilmiyor."))
        is_undo = new_status == OrderStatus.PREPARING
        if is_undo and now - current.ready_at > UNDO_WINDOW:
            raise InvalidTransitionError(_("Geri alma süresi (2 dakika) doldu."))

        old_status = current.status
        self.status = new_status
        self.ready_at = current.ready_at
        self.closed_at = None
        if new_status == OrderStatus.READY:
            self.ready_at = now
        elif is_undo:
            self.ready_at = None
        else:
            self.closed_at = now
        self.save(update_fields=["status", "ready_at", "closed_at"])
        self.history.create(
            changed_by=user, from_status=old_status, to_status=new_status, changed_at=now
        )

    def tracking_url(self, request):
        return request.build_absolute_uri(reverse("tracking:order", args=[self.tracking_token]))

    @property
    def is_active(self):
        return self.status in (OrderStatus.PREPARING, OrderStatus.READY)

    @property
    def is_expired(self):
        """Public pages close after 24 hours (FR-TRK-07)."""
        return timezone.now() - self.created_at > PUBLIC_LIFETIME

    @property
    def can_undo(self):
        return self.status == OrderStatus.READY and timezone.now() - self.ready_at <= UNDO_WINDOW

    @property
    def waiting_minutes(self):
        """Whole minutes from creation until ready, closed or now."""
        end = self.ready_at or self.closed_at or timezone.now()
        return max(0, int((end - self.created_at).total_seconds() // 60))

    @property
    def is_delayed(self):
        return (
            self.status == OrderStatus.PREPARING
            and self.waiting_minutes >= self.restaurant.delay_threshold_min
        )


class OrderStatusHistory(models.Model):
    """One status change. Rows are only added, never edited."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="status_changes",
        null=True,
    )
    from_status = models.CharField(max_length=10, choices=OrderStatus.choices, null=True)
    to_status = models.CharField(max_length=10, choices=OrderStatus.choices)
    changed_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "order_status_history"
        ordering = ["changed_at", "pk"]
        indexes = [models.Index(fields=["order", "changed_at"], name="ix_history_order")]

    def __str__(self):
        return f"{self.from_status} -> {self.to_status}"
