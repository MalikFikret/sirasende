from datetime import timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.tokens import generate_token


class Restaurant(models.Model):
    """A tenant of the platform."""

    name = models.CharField("ad", max_length=120)
    slug = models.SlugField("kısa ad", max_length=60, unique=True)
    address = models.CharField("adres", max_length=255, null=True, blank=True)
    phone = models.CharField("telefon", max_length=20, null=True, blank=True)
    delay_threshold_min = models.PositiveSmallIntegerField(
        "gecikme sınırı (dakika)",
        default=15,
        validators=[MinValueValidator(5), MaxValueValidator(60)],
    )
    is_active = models.BooleanField("aktif", default=True)
    created_at = models.DateTimeField("kayıt zamanı", auto_now_add=True)

    class Meta:
        db_table = "restaurant"
        verbose_name = "restoran"
        verbose_name_plural = "restoranlar"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(delay_threshold_min__range=(5, 60)),
                name="ck_delay_threshold",
            )
        ]

    def __str__(self):
        return self.name

    def next_order_number(self, business_date):
        """Return the next daily number.

        Must run inside a transaction: the restaurant row stays locked until
        commit, so two orders created at the same moment get different numbers.
        """
        Restaurant.objects.select_for_update().get(pk=self.pk)
        last = self.orders.filter(business_date=business_date).aggregate(
            last=models.Max("order_number")
        )["last"]
        return (last or 0) + 1


class DisplayScreen(models.Model):
    """An in-store screen that opens with a secret key instead of a login."""

    restaurant = models.ForeignKey(Restaurant, on_delete=models.CASCADE, related_name="screens")
    name = models.CharField("ad", max_length=80)
    access_key = models.CharField(max_length=64, default=generate_token, editable=False)
    is_active = models.BooleanField("aktif", default=True)
    last_seen_at = models.DateTimeField("son görülme", null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "display_screen"
        verbose_name = "ekran"
        verbose_name_plural = "ekranlar"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["access_key"], name="uq_screen_key")]

    def __str__(self):
        return self.name

    @property
    def is_online(self):
        if self.last_seen_at is None:
            return False
        return timezone.now() - self.last_seen_at < timedelta(minutes=1)

    def regenerate_key(self):
        """Replace the key; the old screen address stops working at once."""
        self.access_key = generate_token()
        self.save(update_fields=["access_key"])
