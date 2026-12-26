from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.orders.models import Order, OrderStatus
from apps.restaurants.models import Restaurant
from apps.stats.services import StatisticsService

from .base import PASSWORD, PanelTestCase


class StatisticsTests(PanelTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager)
        start = timezone.localtime().replace(hour=12, minute=0, second=0, microsecond=0)
        for number, (minutes, status) in enumerate(
            [(10, "COMPLETED"), (20, "COMPLETED"), (None, "CANCELLED")], start=1
        ):
            Order.objects.create(
                restaurant=self.restaurant,
                order_number=number,
                business_date=start.date(),
                status=status,
                created_at=start,
                ready_at=minutes and start + timedelta(minutes=minutes),
            )
        self.place(self.other, self.other_manager)
        self.service = StatisticsService(self.restaurant, start.date(), start.date())

    def test_values(self):
        self.assertEqual(self.service.order_count(), {"total": 3, "completed": 2, "cancelled": 1})
        self.assertEqual(self.service.avg_prep_minutes(), 15.0)
        hours = self.service.orders_per_hour()
        self.assertEqual((hours[12], sum(hours)), (3, 3))  # 12:00 local time, not UTC
        self.assertEqual([order.order_number for order in self.service.delayed_orders()], [2])

    def test_empty_period(self):
        day = timezone.localdate() - timedelta(days=400)
        self.assertIsNone(StatisticsService(self.restaurant, day, day).avg_prep_minutes())
        response = self.client.get(
            reverse("stats:statistics"), {"period": "custom", "start": day, "end": day}
        )
        self.assertContains(response, "Bu dönemde sipariş yok.")

    def test_periods_are_validated_on_the_server(self):
        url = reverse("stats:statistics")
        for query in [
            {"period": "x"},
            {"period": "custom"},
            {"period": "custom", "start": "2026-02-01", "end": "2026-01-01"},
            {"period": "custom", "start": "1990-01-01", "end": "2026-01-01"},
        ]:
            with self.subTest(query=query):
                self.assertContains(self.client.get(url, query), 'role="alert"')
        self.assertContains(self.client.get(url, {"period": "7"}), "hours-chart")


class AccountTests(PanelTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.manager)

    def test_manager_creates_a_staff_account(self):
        data = {"full_name": "New", "username": "new1", "role": "STAFF", "email": ""}
        data |= {"password1": PASSWORD, "password2": PASSWORD}
        self.client.post(reverse("accounts:staff"), data)
        user = User.objects.get(username="new1")
        self.assertEqual((user.restaurant, user.role), (self.restaurant, "STAFF"))

    def test_deactivated_account_is_locked_out(self):
        session = Client()
        session.force_login(self.staff)
        self.client.post(reverse("accounts:staff_toggle", args=[self.staff.pk]))
        self.assertEqual(session.get(reverse("orders:panel")).status_code, 302)

    def test_manager_cannot_deactivate_himself(self):
        self.client.post(reverse("accounts:staff_toggle", args=[self.manager.pk]))
        self.manager.refresh_from_db()
        self.assertTrue(self.manager.is_active)

    def test_manager_resets_a_password(self):
        url = reverse("accounts:staff_password", args=[self.staff.pk])
        self.client.post(url, {"new_password1": "Another-1x", "new_password2": "Another-1x"})
        self.assertTrue(Client().login(username="staff1", password="Another-1x"))

    def test_user_changes_own_password_and_profile(self):
        url = reverse("accounts:account")
        data = {"action": "password", "old_password": PASSWORD}
        data |= {"new_password1": "Another-1x", "new_password2": "Another-1x"}
        self.client.post(url, data)
        self.assertEqual(self.client.get(url).status_code, 200)  # Still logged in.
        self.client.post(url, {"action": "profile", "full_name": "Changed", "email": ""})
        self.manager.refresh_from_db()
        self.assertEqual(self.manager.full_name, "Changed")
        self.assertTrue(self.manager.check_password("Another-1x"))


class RestaurantTests(PanelTestCase):
    def test_settings_are_validated(self):
        self.client.force_login(self.manager)
        url = reverse("restaurants:settings")
        data = {"name": "Renamed", "address": "", "phone": "", "delay_threshold_min": 61}
        self.client.post(url, data)
        self.restaurant.refresh_from_db()
        self.assertEqual(self.restaurant.delay_threshold_min, 15)
        self.client.post(url, data | {"delay_threshold_min": 20})
        self.restaurant.refresh_from_db()
        self.assertEqual(
            (self.restaurant.name, self.restaurant.delay_threshold_min), ("Renamed", 20)
        )

    def test_administrator_registers_and_closes_a_restaurant(self):
        admin = User.objects.create_superuser("root", PASSWORD, full_name="Root")
        self.client.force_login(admin)
        data = {"name": "New", "slug": "new", "delay_threshold_min": 15}
        data |= {"manager_full_name": "Boss", "manager_username": "boss"}
        self.client.post("/admin/restaurants/restaurant/add/", data | {"manager_password": "1234"})
        self.assertFalse(Restaurant.objects.filter(slug="new").exists())  # Weak password.
        self.client.post(
            "/admin/restaurants/restaurant/add/", data | {"manager_password": PASSWORD}
        )
        restaurant = Restaurant.objects.get(slug="new")
        boss = Client()
        login = {"username": "boss", "password": PASSWORD}
        self.assertRedirects(boss.post("/login/", login), "/panel/")

        change = f"/admin/restaurants/restaurant/{restaurant.pk}/change/"
        self.client.post(change, {"name": "New", "slug": "new", "delay_threshold_min": 15})
        self.assertRedirects(boss.get("/panel/"), "/login/")
        self.assertContains(boss.post("/login/", login), "kapatılmış")

    def test_administrator_adds_a_manager_to_a_restaurant_without_users(self):
        self.restaurant.users.all().delete()
        self.client.force_login(User.objects.create_superuser("root", PASSWORD, full_name="Root"))
        url = "/admin/accounts/user/add/"
        data = {"full_name": "Boss", "username": "boss", "email": "", "role": "MANAGER"}
        data |= {"password1": PASSWORD, "password2": PASSWORD}
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, data)  # No restaurant.
        self.client.post(
            url, data | {"restaurant": self.restaurant.pk, "password1": "1234", "password2": "1234"}
        )
        self.assertFalse(User.objects.filter(username="boss").exists())
        self.client.post(url, data | {"restaurant": self.restaurant.pk})
        boss = User.objects.get(username="boss")
        self.assertEqual((boss.restaurant, boss.is_manager), (self.restaurant, True))
        self.assertFalse(boss.is_superuser)
        login = {"username": "boss", "password": PASSWORD}
        self.assertRedirects(Client().post("/login/", login), "/panel/")

    def test_administrator_is_sent_to_the_admin(self):
        admin = User.objects.create_superuser("root", PASSWORD, full_name="Root")
        self.client.force_login(admin)
        self.assertRedirects(self.client.get("/panel/"), "/admin/")


class DemoDataTests(PanelTestCase):
    def test_seed_demo_is_consistent(self):
        call_command("seed_demo", days=2, password=PASSWORD, stdout=StringIO())
        orders = Order.objects.filter(restaurant__slug="kervan-doner")
        self.assertTrue(orders.exists())
        self.assertFalse(orders.filter(history__isnull=True).exists())
        self.assertFalse(
            orders.exclude(status=OrderStatus.CANCELLED).filter(ready_at=None).exists()
        )
