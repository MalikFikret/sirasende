from datetime import timedelta

from django.test import Client
from django.urls import reverse
from django.utils import timezone

from apps.orders.models import Order, OrderStatus

from .base import PanelTestCase


class TrackingTests(PanelTestCase):
    def setUp(self):
        super().setUp()
        self.order = self.place(note="internal note")
        self.page = reverse("tracking:order", args=[self.order.tracking_token])
        self.status = reverse("tracking:status", args=[self.order.tracking_token])
        self.customer = Client()  # Not logged in.

    def test_page_opens_without_login_and_hides_the_note(self):
        response = self.customer.get(self.page)
        self.assertContains(response, "Restaurant one")
        self.assertContains(response, "Hazırlanıyor")
        self.assertNotContains(response, "internal note")
        self.assertNotContains(response, self.staff.full_name)

    def test_polling_continues_until_the_order_is_closed(self):
        # Ready is not final: the staff can undo it, and the phone must follow.
        for status in [None, OrderStatus.READY, OrderStatus.PREPARING, OrderStatus.READY]:
            if status:
                self.order.change_status(status, self.staff)
            self.assertContains(self.customer.get(self.status), "every 4s")  # Also checks 200.
        self.order.change_status(OrderStatus.COMPLETED, self.staff)
        response = self.customer.get(self.status)
        self.assertEqual(response.status_code, 286)  # HTMX: stop polling
        self.assertNotIn("hx-get", response.content.decode())

    def test_final_messages(self):
        self.order.change_status(OrderStatus.CANCELLED, self.staff)
        self.assertContains(self.customer.get(self.page), "İptal edildi")

    def test_unknown_token(self):
        for name in ["tracking:order", "tracking:status"]:
            response = self.customer.get(reverse(name, args=["x" * 43]))
            self.assertContains(response, "Sipariş bulunamadı", status_code=404)

    def test_page_closes_after_24_hours(self):
        Order.objects.filter(pk=self.order.pk).update(
            created_at=timezone.now() - timedelta(hours=25)
        )
        response = self.customer.get(self.page)
        self.assertContains(response, "Bu sipariş kapandı")
        self.assertEqual(self.customer.get(self.status).status_code, 286)


class DisplayTests(PanelTestCase):
    def setUp(self):
        super().setUp()
        self.screen = self.restaurant.screens.create(name="TV")
        self.customer = Client()

    def numbers(self):
        url = reverse("display:numbers", args=[self.screen.access_key])
        return self.customer.get(url)

    def test_board_shows_only_numbers(self):
        order = self.place(note="internal note")
        self.place(self.other, self.other_manager)
        order.change_status(OrderStatus.READY, self.staff)
        response = self.numbers()
        self.assertEqual((response.context["preparing"], response.context["ready"]), ([], [1]))
        self.assertNotContains(response, "internal note")
        self.assertNotContains(response, self.staff.full_name)
        order.change_status(OrderStatus.COMPLETED, self.staff)
        self.assertEqual(self.numbers().context["ready"], [])

    def test_last_request_is_recorded(self):
        self.numbers()
        self.screen.refresh_from_db()
        self.assertTrue(self.screen.is_online)

    def test_closed_screen_or_restaurant_and_old_key(self):
        self.assertEqual(self.numbers().status_code, 200)
        self.client.force_login(self.manager)
        self.client.post(reverse("restaurants:screen_new_key", args=[self.screen.pk]))
        self.assertEqual(self.numbers().status_code, 404)
        self.screen.refresh_from_db()
        self.assertEqual(self.numbers().status_code, 200)
        self.client.post(reverse("restaurants:screen_toggle", args=[self.screen.pk]))
        self.assertEqual(self.numbers().status_code, 404)
