"""Модульные тесты моделей Equipment и Reservation и серверных ограничений."""

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from booking.models import Equipment, Reservation


class ReservationModelTests(TestCase):
    """Проверка правил интервалов [start, end), активности приборов и целостности связей."""

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="tester", password="Test-pass-123"
        )
        self.eq = Equipment.objects.create(
            name="Ноутбук", inventory_number="NB-001", is_active=True
        )
        self.eq_second = Equipment.objects.create(
            name="Проектор", inventory_number="PR-002", is_active=True
        )
        self.eq_inactive = Equipment.objects.create(
            name="Сканер", inventory_number="SC-003", is_active=False
        )
        self.start = timezone.make_aware(datetime(2026, 11, 10, 10, 0))
        self.end = self.start + timedelta(hours=2)

    def create_reservation(self, start, end, equipment=None, confirmed=True):
        item = Reservation(
            equipment=equipment or self.eq,
            user=self.user,
            start=start,
            end=end,
            purpose="Учебное занятие",
            confirmed=confirmed,
        )
        item.full_clean()
        item.save()
        return item

    def test_valid_reservation_is_saved(self):
        self.create_reservation(self.start, self.end)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_overlapping_reservation_is_rejected(self):
        self.create_reservation(self.start, self.end)
        with self.assertRaises(ValidationError):
            self.create_reservation(
                self.start + timedelta(minutes=30),
                self.end + timedelta(minutes=30),
            )
        self.assertEqual(Reservation.objects.count(), 1)

    def test_touching_intervals_are_allowed(self):
        self.create_reservation(self.start, self.end)
        self.create_reservation(self.end, self.end + timedelta(hours=1))
        self.assertEqual(Reservation.objects.count(), 2)

    def test_end_before_or_equal_start_is_rejected(self):
        # Обратный интервал
        with self.assertRaises(ValidationError):
            self.create_reservation(self.end, self.start)
        # Интервал нулевой длительности
        with self.assertRaises(ValidationError):
            self.create_reservation(self.start, self.start)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_inactive_equipment_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.create_reservation(self.start, self.end, equipment=self.eq_inactive)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_different_equipment_same_interval_is_allowed(self):
        self.create_reservation(self.start, self.end, equipment=self.eq)
        self.create_reservation(self.start, self.end, equipment=self.eq_second)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_editing_own_reservation_does_not_conflict_with_self(self):
        item = self.create_reservation(self.start, self.end)
        item.end = self.end + timedelta(minutes=30)
        item.purpose = "Продлённое занятие"
        item.full_clean()
        item.save()
        item.refresh_from_db()
        self.assertEqual(item.purpose, "Продлённое занятие")

    def test_equipment_protect_prevents_deletion_with_reservations(self):
        self.create_reservation(self.start, self.end)
        with self.assertRaises(ProtectedError):
            self.eq.delete()
