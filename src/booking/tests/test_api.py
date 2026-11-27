"""Автоматические тесты REST API эндпоинта /booking/api/reservations/."""

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from booking.models import Equipment, Reservation


class ReservationAPITests(TestCase):
    """Проверка авторизации, формата JSON и изоляции данных пользователя в API."""

    def setUp(self):
        User = get_user_model()
        self.user1 = User.objects.create_user("api-user-1", password="pass-12345")
        self.user2 = User.objects.create_user("api-user-2", password="pass-12345")
        self.eq = Equipment.objects.create(name="Ноутбук", inventory_number="API-001")
        self.start = timezone.make_aware(datetime(2026, 11, 22, 10, 0))

    def test_authenticated_user_gets_json_array(self):
        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_unauthenticated_request_is_denied_with_403(self):
        # При SessionAuthentication по умолчанию в DRF анонимный запрос получает HTTP 403
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 403)

    def test_api_returns_expected_json_fields_for_owner(self):
        item = Reservation.objects.create(
            equipment=self.eq,
            user=self.user1,
            start=self.start,
            end=self.start + timedelta(hours=2),
            purpose="Отладка API",
            confirmed=True,
        )
        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(
            payload[0],
            {"id": item.pk, "purpose": "Отладка API", "confirmed": True},
        )

    def test_api_hides_other_users_reservations(self):
        own = Reservation.objects.create(
            equipment=self.eq,
            user=self.user1,
            start=self.start,
            end=self.start + timedelta(hours=1),
            purpose="Запись владельца",
            confirmed=True,
        )
        Reservation.objects.create(
            equipment=self.eq,
            user=self.user2,
            start=self.start + timedelta(hours=2),
            end=self.start + timedelta(hours=3),
            purpose="Чужая секретная запись",
            confirmed=True,
        )

        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["id"], own.pk)
        self.assertNotIn("Чужая секретная запись", str(payload))

    def test_api_reflects_cancelled_state_in_json(self):
        item = Reservation.objects.create(
            equipment=self.eq,
            user=self.user1,
            start=self.start,
            end=self.start + timedelta(hours=1),
            purpose="Отменённая заявка",
            confirmed=False,
        )
        self.client.force_login(self.user1)
        response = self.client.get(reverse("reservation_api"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [{"id": item.pk, "purpose": "Отменённая заявка", "confirmed": False}],
        )
