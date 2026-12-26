import os
import random
import secrets
from datetime import datetime, time, timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.orders.models import Order, OrderStatus, OrderStatusHistory
from apps.restaurants.models import DisplayScreen, Restaurant

# Orders arrive mostly at lunch and dinner time.
HOUR_WEIGHTS = {11: 3, 12: 9, 13: 10, 14: 5, 15: 2, 16: 2, 17: 4, 18: 8, 19: 10, 20: 7, 21: 4}
NOTES = [None, None, None, "Soğansız", "Paket", "Ekstra sos", "Acısız"]


class Command(BaseCommand):
    help = "Create two demo restaurants with accounts and past orders."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30)
        parser.add_argument("--password", help="Default: DEMO_PASSWORD, or random")

        parser.add_argument("--if-empty", action="store_true", help="Do nothing if data exists")

    @transaction.atomic
    def handle(self, *args, **options):
        if Restaurant.objects.filter(slug__in=["kervan-doner", "liman-burger"]).exists():
            if options["if_empty"]:
                self.stdout.write("Demo data already exists.")
                return
            raise CommandError("Demo data already exists.")
        password = (
            options["password"] or os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(9)
        )
        randomizer = random.Random(371)
        for name, slug, prefix in [
            ("Kervan Döner", "kervan-doner", "kervan"),
            ("Liman Burger", "liman-burger", "liman"),
        ]:
            restaurant = Restaurant.objects.create(name=name, slug=slug, address="Sivas Merkez")
            manager = User.objects.create_user(
                f"{prefix}.yonetici",
                password,
                full_name="Demo Yönetici",
                restaurant=restaurant,
                role=User.Role.MANAGER,
            )
            User.objects.create_user(
                f"{prefix}.personel", password, full_name="Demo Personel", restaurant=restaurant
            )
            DisplayScreen.objects.create(restaurant=restaurant, name="Kasa ekranı")
            for days_ago in range(options["days"], 0, -1):
                self._one_day(restaurant, manager, days_ago, randomizer)
        self.stdout.write(self.style.SUCCESS("Demo data created."))
        self.stdout.write("Accounts: kervan.yonetici, kervan.personel, liman.yonetici, ...")
        if not (options["password"] or os.environ.get("DEMO_PASSWORD")):
            self.stdout.write(f"Password: {password}")

    def _one_day(self, restaurant, user, days_ago, randomizer):
        date = timezone.localdate() - timedelta(days=days_ago)
        hours = randomizer.choices(
            list(HOUR_WEIGHTS), weights=HOUR_WEIGHTS.values(), k=randomizer.randint(25, 45)
        )
        moments = sorted(
            timezone.make_aware(datetime.combine(date, time(h, randomizer.randint(0, 59))))
            for h in hours
        )
        for number, created in enumerate(moments, start=1):
            ready = created + timedelta(seconds=randomizer.triangular(180, 1500, 520))
            cancelled = randomizer.random() < 0.05
            order = Order.objects.create(
                restaurant=restaurant,
                created_by=user,
                order_number=number,
                business_date=date,
                status=OrderStatus.CANCELLED if cancelled else OrderStatus.COMPLETED,
                note=randomizer.choice(NOTES),
                created_at=created,
                ready_at=None if cancelled else ready,
                closed_at=ready + timedelta(minutes=randomizer.randint(1, 6)),
            )
            steps = [(None, OrderStatus.PREPARING, created)]
            if cancelled:
                steps.append((OrderStatus.PREPARING, OrderStatus.CANCELLED, order.closed_at))
            else:
                steps.append((OrderStatus.PREPARING, OrderStatus.READY, ready))
                steps.append((OrderStatus.READY, OrderStatus.COMPLETED, order.closed_at))
            OrderStatusHistory.objects.bulk_create(
                OrderStatusHistory(
                    order=order, changed_by=user, from_status=old, to_status=new, changed_at=moment
                )
                for old, new, moment in steps
            )
