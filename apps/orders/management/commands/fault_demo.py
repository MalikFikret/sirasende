import time

from django.core.management.base import BaseCommand
from django.db import InterfaceError, OperationalError, connection, transaction

from apps.orders.models import Order
from apps.restaurants.models import Restaurant


class Command(BaseCommand):
    """Fault injection: lose the database in the middle of creating an order.

    The command inserts the order row, waits, and only then inserts the history
    row. Stop the database while it waits: the half-finished order must not
    exist after the database starts again.
    """

    help = "Open an order transaction and wait, so that the database can be stopped."

    def add_arguments(self, parser):
        parser.add_argument("--seconds", type=int, default=20)

    def handle(self, *args, **options):
        restaurant = Restaurant.objects.filter(is_active=True).order_by("pk").first()
        if restaurant is None:
            self.stdout.write("No restaurant. Run: python manage.py seed_demo")
            return
        self.stdout.write(f"Orders before: {Order.objects.count()}")
        try:
            with transaction.atomic():
                order = Order.objects.create(
                    restaurant=restaurant,
                    order_number=999999,
                    business_date="2000-01-01",
                    note="fault demo",
                )
                self.stdout.write(f"BEGIN; INSERT customer_order id={order.pk} (not committed)")
                self.stdout.write(self.style.WARNING("Now run in another terminal: docker stop db"))
                time.sleep(options["seconds"])
                order.history.create(to_status=order.status)
                self.stdout.write("INSERT order_status_history")
                transaction.set_rollback(True)  # Never keep the demo row.
        except (OperationalError, InterfaceError) as error:
            self.stdout.write(self.style.ERROR(f"Connection lost: {type(error).__name__}"))
            self.stdout.write("The transaction was never committed: PostgreSQL rolls it back.")
        else:
            self.stdout.write("The database was not stopped; the demo row was rolled back.")
        connection.close()
        self._wait_for_database()
        self.stdout.write(f"Orders after: {Order.objects.count()}")
        half = Order.objects.filter(history__isnull=True).count()
        self.stdout.write(self.style.SUCCESS(f"Orders without a history row: {half}"))

    def _wait_for_database(self):
        told = False
        while True:
            try:
                connection.ensure_connection()
                return
            except OperationalError:
                if not told:
                    self.stdout.write(self.style.WARNING("Waiting... run: docker start db"))
                    told = True
                time.sleep(1)
