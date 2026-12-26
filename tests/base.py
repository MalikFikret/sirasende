from django.core.cache import cache
from django.test import TestCase

from apps.accounts.models import User
from apps.orders.models import Order
from apps.restaurants.models import Restaurant

PASSWORD = "long-test-pass-1"


def make_restaurant(slug="one", **fields):
    return Restaurant.objects.create(name=f"Restaurant {slug}", slug=slug, **fields)


def make_user(restaurant, username, role=User.Role.STAFF, **fields):
    fields.setdefault("full_name", f"Name {username}")
    return User.objects.create_user(username, PASSWORD, restaurant=restaurant, role=role, **fields)


class PanelTestCase(TestCase):
    """Two restaurants, each with its own manager; the first also has a staff member."""

    @classmethod
    def setUpTestData(cls):
        cls.restaurant = make_restaurant("one")
        cls.other = make_restaurant("two")
        cls.manager = make_user(cls.restaurant, "manager1", User.Role.MANAGER)
        cls.staff = make_user(cls.restaurant, "staff1")
        cls.other_manager = make_user(cls.other, "manager2", User.Role.MANAGER)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.staff)

    def place(self, restaurant=None, user=None, note=""):
        return Order.objects.place(restaurant or self.restaurant, user or self.staff, note)
