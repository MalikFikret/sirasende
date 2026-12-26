import logging
from unittest import mock

from django.contrib.auth.hashers import identify_hasher
from django.db import OperationalError
from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.core.logging import MaskingFormatter, mask
from apps.orders.models import Order

from .base import PASSWORD, PanelTestCase

SQL_INJECTION = "' OR '1'='1; DROP TABLE users;--"
XSS = "<script>alert('XSS')</script>"


class InjectionTests(PanelTestCase):
    def test_sql_injection_in_search_is_plain_text(self):
        self.place(note="secret note")
        response = self.client.get(reverse("orders:history"), {"q": SQL_INJECTION})
        self.assertEqual(response.context["page"].paginator.count, 0)
        self.assertEqual(Order.objects.count(), 1)

    def test_sql_injection_is_sent_as_a_parameter(self):
        sql, params = Order.objects.search(SQL_INJECTION).query.sql_with_params()
        self.assertNotIn("DROP TABLE", sql)
        self.assertIn("DROP TABLE", str(params))

    def test_sql_injection_in_login(self):
        response = Client().post(
            reverse("accounts:login"), {"username": SQL_INJECTION, "password": SQL_INJECTION}
        )
        self.assertContains(response, "Kullanıcı adı veya parola hatalı.")

    def test_script_in_a_note_is_escaped(self):
        self.client.post(reverse("orders:new"), {"note": XSS})
        for name in ["orders:active", "orders:history"]:
            response = self.client.get(reverse(name))
            self.assertNotContains(response, "<script>alert")
            self.assertContains(response, "&lt;script&gt;alert")

    def test_script_in_the_search_box_is_escaped(self):
        response = self.client.get(reverse("orders:history"), {"q": XSS})
        self.assertNotContains(response, "<script>alert")

    def test_browser_may_run_only_our_scripts(self):
        policy = self.client.get(reverse("orders:panel"))["Content-Security-Policy"]
        self.assertIn("script-src 'self';", policy)
        self.assertNotIn("unsafe", policy)

    def test_post_without_csrf_token_is_refused(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        self.assertEqual(client.post(reverse("orders:new")).status_code, 403)
        self.assertEqual(Order.objects.count(), 0)


class TenantIsolationTests(PanelTestCase):
    def test_orders_of_another_restaurant_do_not_exist_for_the_user(self):
        foreign = self.place(self.other, self.other_manager, note="foreign note")
        status = reverse("orders:status", args=[foreign.pk])
        self.assertEqual(self.client.post(status, {"status": "READY"}).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("orders:ticket", args=[foreign.pk])).status_code, 404
        )
        for name in ["orders:active", "orders:history"]:
            self.assertNotContains(self.client.get(reverse(name)), "foreign note")
        foreign.refresh_from_db()
        self.assertEqual(foreign.status, "PREPARING")

    def test_manager_cannot_touch_accounts_or_screens_of_another_restaurant(self):
        screen = self.other.screens.create(name="TV")
        self.client.force_login(self.manager)
        for name, pk in [
            ("accounts:staff_toggle", self.other_manager.pk),
            ("accounts:staff_password", self.other_manager.pk),
            ("restaurants:screen_toggle", screen.pk),
            ("restaurants:screen_new_key", screen.pk),
        ]:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name, args=[pk])).status_code, 404)


class RoleTests(PanelTestCase):
    MANAGER_PAGES = [
        "stats:statistics",
        "accounts:staff",
        "restaurants:screens",
        "restaurants:settings",
    ]

    def test_manager_pages(self):
        for name in self.MANAGER_PAGES:
            with self.subTest(name=name):
                self.client.force_login(self.staff)
                self.assertEqual(self.client.get(reverse(name)).status_code, 403)
                self.client.force_login(self.manager)
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_visitors_are_sent_to_the_login_page(self):
        for name in ["orders:panel", "orders:history", "accounts:account", *self.MANAGER_PAGES]:
            with self.subTest(name=name):
                self.assertIn("/login/", Client().get(reverse(name)).url)

    def test_expired_session_redirects_the_whole_page(self):
        response = Client().get(reverse("orders:active"), headers={"HX-Request": "true"})
        self.assertEqual(response.headers["HX-Redirect"], reverse("accounts:login"))

    def test_panel_users_cannot_open_the_platform_admin(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get("/admin/").status_code, 302)


class PasswordTests(PanelTestCase):
    def test_password_is_stored_as_a_salted_hash(self):
        self.assertNotIn(PASSWORD, self.staff.password)
        self.assertEqual(identify_hasher(self.staff.password).algorithm, "pbkdf2_sha256")
        self.assertNotEqual(self.staff.password, self.manager.password)

    def test_account_is_locked_after_five_failures(self):
        client = Client()
        url = reverse("accounts:login")
        for _ in range(5):
            client.post(url, {"username": "staff1", "password": "wrong"})
        response = client.post(url, {"username": "staff1", "password": PASSWORD})
        self.assertContains(response, "Çok fazla hatalı deneme")
        response = client.post(url, {"username": "manager1", "password": PASSWORD})
        self.assertEqual(response.status_code, 302)


class GracefulDegradationTests(PanelTestCase):
    """The database disappears: a clear message, no stack trace, no crash."""

    ERROR = OperationalError("connection to server at 10.0.0.5 failed: refused")

    def test_lost_database_gives_a_clean_503(self):
        with mock.patch.object(Order.objects.__class__, "place", side_effect=self.ERROR):
            page = self.client.post(reverse("orders:new"))
            fragment = self.client.post(reverse("orders:new"), headers={"HX-Request": "true"})
        for response in (page, fragment):
            self.assertContains(response, "içbir değişiklik kaydedilmedi", status_code=503)
            self.assertNotContains(response, "10.0.0.5", status_code=503)
            self.assertNotContains(response, "Traceback", status_code=503)
        self.assertEqual(self.client.get(reverse("orders:panel")).status_code, 200)

    def test_unexpected_error_shows_no_details(self):
        client = Client(raise_request_exception=False)
        client.force_login(self.staff)
        with mock.patch.object(
            Order.objects.__class__, "place", side_effect=ValueError("internal detail")
        ):
            response = client.post(reverse("orders:new"))
        self.assertContains(response, "Beklenmeyen bir hata", status_code=500)
        self.assertNotContains(response, "internal detail", status_code=500)


class PrivacyTests(PanelTestCase):
    def test_account_is_deleted_with_one_click(self):
        order = self.place()
        response = self.client.post(reverse("accounts:delete_account"), follow=True)
        self.assertContains(response, "silindi")
        self.assertFalse(User.objects.filter(username="staff1").exists())
        order.refresh_from_db()  # The order stays, without the person.
        self.assertIsNone(order.created_by)
        self.assertIsNone(order.history.get().changed_by)

    def test_account_cannot_be_deleted_by_a_link(self):
        self.assertEqual(self.client.get(reverse("accounts:delete_account")).status_code, 405)

    def test_optional_checkbox_is_not_checked(self):
        order = self.place()
        response = self.client.get(reverse("tracking:order", args=[order.tracking_token]))
        self.assertContains(response, 'id="keep-awake"')
        self.assertNotContains(response, "checked")


class LogMaskTests(SimpleTestCase):
    def test_personal_data_and_secrets_are_masked(self):
        cases = {
            "user_id=42 email=ayse@okul.edu.tr": "user_id=42 email=***@***.edu.tr",
            "phone 0532 123 45 67": "phone *** 67",
            "phone +905321234567": "phone *** 67",
            "password=hunter2 ok": "password=*** ok",
            "GET /t/AbCdEfGhIjKlMnOpQrStUv/status/": "GET /t/AbCd***/status/",
            "order_id=1234567890123": "order_id=1234567890123",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(mask(text), expected)

    def test_formatter_masks_the_arguments(self):
        record = logging.LogRecord("x", 20, "", 0, "email=%s", ("a@b.com",), None)
        self.assertEqual(MaskingFormatter().format(record), "email=***@***.com")


@override_settings(SECURE_SSL_REDIRECT=True)
class HttpsTests(SimpleTestCase):
    def test_http_is_redirected_to_https(self):
        response = self.client.get("/login/")
        self.assertEqual((response.status_code, response.url[:8]), (301, "https://"))
