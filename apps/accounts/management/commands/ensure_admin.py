import os

from django.core.management.base import BaseCommand

from apps.accounts.models import User


class Command(BaseCommand):
    help = "Create the platform administrator from environment variables, if there is none."

    def handle(self, *args, **options):
        if User.objects.filter(is_superuser=True).exists():
            self.stdout.write("Administrator already exists.")
            return
        username = os.environ.get("ADMIN_USERNAME")
        password = os.environ.get("ADMIN_PASSWORD")
        if not username or not password:
            self.stdout.write("ADMIN_USERNAME / ADMIN_PASSWORD not set, nothing created.")
            return
        User.objects.create_superuser(username, password, full_name="Platform Admin")
        self.stdout.write(self.style.SUCCESS("Administrator created."))
