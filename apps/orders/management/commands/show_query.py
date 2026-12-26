from django.core.management.base import BaseCommand

from apps.orders.models import Order


class Command(BaseCommand):
    """Show that a search text is sent as a parameter, not as part of the SQL."""

    help = "Print the SQL and the parameters of an order search."

    def add_arguments(self, parser):
        parser.add_argument("text", nargs="?", default="' OR '1'='1; DROP TABLE users;--")

    def handle(self, *args, **options):
        orders = Order.objects.search(options["text"])
        sql, params = orders.only("id", "note").query.sql_with_params()
        self.stdout.write(self.style.WARNING("SQL sent to PostgreSQL:"))
        self.stdout.write(sql)
        self.stdout.write(self.style.WARNING("Parameters, sent separately as plain text:"))
        self.stdout.write(repr(params))
        self.stdout.write(self.style.SUCCESS(f"Matching orders: {orders.count()}"))
