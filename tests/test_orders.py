from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest import mock

from django.db import IntegrityError, OperationalError, connection, transaction
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from apps.orders.models import InvalidTransitionError, Order, OrderStatus, OrderStatusHistory

from .base import PanelTestCase, make_restaurant, make_user


class OrderNumberTests(PanelTestCase):
    def test_numbers_start_at_one_for_each_restaurant(self):
        self.assertEqual(self.place().order_number, 1)
        self.assertEqual(self.place().order_number, 2)
        self.assertEqual(self.place(self.other, self.other_manager).order_number, 1)

    def test_numbers_restart_at_local_midnight(self):
        # 20:59 and 21:01 UTC are 23:59 and 00:01 in Istanbul.
        with mock.patch("django.utils.timezone.now") as now:
            now.return_value = datetime(2026, 12, 1, 20, 59, tzinfo=UTC)
            before = self.place()
            now.return_value = datetime(2026, 12, 1, 21, 1, tzinfo=UTC)
            after = self.place()
        self.assertEqual((str(before.business_date), before.order_number), ("2026-12-01", 1))
        self.assertEqual((str(after.business_date), after.order_number), ("2026-12-02", 1))

    def test_database_refuses_a_duplicate_number(self):
        order = self.place()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Order.objects.create(
                restaurant=self.restaurant,
                order_number=order.order_number,
                business_date=order.business_date,
            )

    def test_tokens_are_long_and_unique(self):
        tokens = {self.place().tracking_token for _ in range(20)}
        self.assertEqual(len(tokens), 20)
        self.assertTrue(all(len(token) >= 43 for token in tokens))  # 256 bits


class ConcurrencyTests(TransactionTestCase):
    def test_simultaneous_orders_get_different_numbers(self):
        restaurant = make_restaurant()
        user = make_user(restaurant, "staff")

        def place(_):
            try:
                return Order.objects.place(restaurant, user).order_number
            finally:
                connection.close()

        with ThreadPoolExecutor(8) as pool:
            numbers = list(pool.map(place, range(24)))
        self.assertEqual(sorted(numbers), list(range(1, 25)))


class StatusTests(PanelTestCase):
    def test_every_transition_of_the_state_machine(self):
        allowed = {
            ("PREPARING", "READY"),
            ("PREPARING", "CANCELLED"),
            ("READY", "COMPLETED"),
            ("READY", "CANCELLED"),
            ("READY", "PREPARING"),
        }
        for old in OrderStatus.values:
            for new in OrderStatus.values:
                with self.subTest(old=old, new=new):
                    order = self.place()
                    ready_at = timezone.now() if old == "READY" else None
                    Order.objects.filter(pk=order.pk).update(status=old, ready_at=ready_at)
                    if (old, new) in allowed:
                        order.change_status(new, self.staff)
                        order.refresh_from_db()
                        self.assertEqual(order.status, new)
                    else:
                        with self.assertRaises(InvalidTransitionError):
                            order.change_status(new, self.staff)

    def test_history_keeps_time_and_user(self):
        order = self.place()
        order.change_status(OrderStatus.READY, self.manager)
        rows = list(order.history.values_list("from_status", "to_status", "changed_by"))
        self.assertEqual(
            rows,
            [(None, "PREPARING", self.staff.pk), ("PREPARING", "READY", self.manager.pk)],
        )

    def test_undo_only_within_two_minutes(self):
        order = self.place()
        order.change_status(OrderStatus.READY, self.staff)
        Order.objects.filter(pk=order.pk).update(ready_at=timezone.now() - timedelta(minutes=3))
        with self.assertRaises(InvalidTransitionError):
            order.change_status(OrderStatus.PREPARING, self.staff)

    def test_undo_clears_the_ready_time(self):
        order = self.place()
        order.change_status(OrderStatus.READY, self.staff)
        order.change_status(OrderStatus.PREPARING, self.staff)
        order.refresh_from_db()
        self.assertIsNone(order.ready_at)


class AtomicityTests(PanelTestCase):
    """A failure in the middle must not leave a partial record."""

    def test_order_is_rolled_back_when_the_history_row_fails(self):
        with (
            mock.patch.object(OrderStatusHistory, "save", side_effect=OperationalError("lost")),
            self.assertRaises(OperationalError),
        ):
            self.place()
        self.assertEqual(Order.objects.count(), 0)

    def test_status_is_rolled_back_when_the_history_row_fails(self):
        order = self.place()
        with (
            mock.patch.object(OrderStatusHistory, "save", side_effect=OperationalError("lost")),
            self.assertRaises(OperationalError),
        ):
            order.change_status(OrderStatus.READY, self.staff)
        order.refresh_from_db()
        self.assertEqual(order.status, OrderStatus.PREPARING)


class PanelViewTests(PanelTestCase):
    def test_create_order_returns_number_and_qr(self):
        response = self.client.post(reverse("orders:new"), {"note": "Soğansız"})
        order = Order.objects.get()
        self.assertContains(response, "data:image/svg+xml;base64,")
        self.assertContains(response, reverse("tracking:order", args=[order.tracking_token]))
        self.assertEqual((order.note, order.created_by), ("Soğansız", self.staff))

    def test_server_rejects_a_long_note(self):
        response = self.client.post(reverse("orders:new"), {"note": "x" * 201})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Order.objects.count(), 0)

    def test_change_status(self):
        order = self.place()
        url = reverse("orders:status", args=[order.pk])
        self.assertEqual(self.client.post(url, {"status": "READY"}).status_code, 200)
        self.assertEqual(self.client.post(url, {"status": "WRONG"}).status_code, 400)
        self.client.post(url, {"status": "COMPLETED"})
        self.assertEqual(self.client.post(url, {"status": "READY"}).status_code, 400)

    def test_delayed_order_is_marked(self):
        order = self.place()
        Order.objects.filter(pk=order.pk).update(created_at=timezone.now() - timedelta(minutes=16))
        self.assertContains(self.client.get(reverse("orders:active")), "Gecikti")

    def test_ticket_can_be_shown_again_only_for_active_orders(self):
        order = self.place()
        url = reverse("orders:ticket", args=[order.pk])
        self.assertContains(self.client.get(url), "data:image/svg+xml")
        order.change_status(OrderStatus.CANCELLED, self.staff)
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_search_by_number_date_and_note(self):
        self.place(note="Paket")
        self.place()
        url = reverse("orders:history")
        today = timezone.localdate().isoformat()
        for query, count in [
            ({}, 2),
            ({"q": "2"}, 1),
            ({"q": "paket"}, 1),
            ({"date": today}, 2),
            ({"date": "2020-01-01"}, 0),
        ]:
            with self.subTest(query=query):
                page = self.client.get(url, query).context["page"]
                self.assertEqual(page.paginator.count, count)
