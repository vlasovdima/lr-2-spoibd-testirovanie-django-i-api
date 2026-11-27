"""Интеграционные тесты представлений, доступа, отмены, фильтрации и HTTP-проверок."""

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from booking.models import Equipment, Reservation


class BookingAccessTests(TestCase):
    """Тесты прав доступа и базового редактирования через TestCase.client."""

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user("owner", password="pass-12345")
        self.other = User.objects.create_user("other", password="pass-12345")
        self.eq = Equipment.objects.create(name="Проектор", inventory_number="PR-001")
        start = timezone.make_aware(datetime(2026, 11, 12, 9, 0))
        self.item = Reservation.objects.create(
            equipment=self.eq,
            user=self.owner,
            start=start,
            end=start + timedelta(hours=1),
            purpose="Лекция",
            confirmed=True,
        )

    def test_other_user_cannot_open_edit_form(self):
        self.client.force_login(self.other)
        url = reverse("reservation_edit", args=[self.item.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_owner_can_open_edit_form(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_edit", args=[self.item.pk]))
        self.assertEqual(response.status_code, 200)


class BookingWorkflowTests(TestCase):
    """Самостоятельные тесты отмены, фильтрации, изоляции и негативных HTTP-сценариев."""

    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user("student1", password="pass-12345")
        self.other = User.objects.create_user("student2", password="pass-12345")
        self.eq1 = Equipment.objects.create(name="Ноутбук", inventory_number="NB-101")
        self.eq2 = Equipment.objects.create(name="Осциллограф", inventory_number="OSC-102")
        self.day1 = timezone.make_aware(datetime(2026, 11, 15, 10, 0))
        self.day2 = timezone.make_aware(datetime(2026, 11, 18, 14, 0))

    # --- Задание 1: Отмена бронирования ---

    def test_owner_can_cancel_reservation_without_deleting(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=2),
            purpose="Отменяемая бронь",
            confirmed=True,
        )
        self.client.force_login(self.owner)
        response = self.client.post(reverse("reservation_cancel", args=[item.pk]))
        self.assertRedirects(response, reverse("reservation_list"))
        self.assertEqual(Reservation.objects.count(), 1)
        item.refresh_from_db()
        self.assertFalse(item.confirmed)

    def test_cancelled_slot_becomes_available_for_new_booking(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=2),
            purpose="Старая бронь",
            confirmed=True,
        )
        self.client.force_login(self.owner)
        self.client.post(reverse("reservation_cancel", args=[item.pk]))

        self.client.force_login(self.other)
        response = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-11-15T10:00",
                "end": "2026-11-15T12:00",
                "purpose": "Новая бронь на освободившийся слот",
            },
        )
        self.assertRedirects(response, reverse("reservation_list"))
        self.assertEqual(Reservation.objects.count(), 2)
        self.assertEqual(Reservation.objects.filter(confirmed=True).count(), 1)

    def test_other_user_cannot_cancel_foreign_reservation(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=2),
            purpose="Защищённая бронь",
            confirmed=True,
        )
        self.client.force_login(self.other)
        response = self.client.post(reverse("reservation_cancel", args=[item.pk]))
        self.assertEqual(response.status_code, 404)
        item.refresh_from_db()
        self.assertTrue(item.confirmed)

    # --- Задание 2: Фильтрация и изоляция данных ---

    def test_filter_by_equipment_isolates_matching_and_owner_records(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Моя бронь ноутбука",
        )
        Reservation.objects.create(
            equipment=self.eq2,
            user=self.owner,
            start=self.day2,
            end=self.day2 + timedelta(hours=1),
            purpose="Моя бронь осциллографа",
        )
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.other,
            start=self.day1 + timedelta(hours=4),
            end=self.day1 + timedelta(hours=5),
            purpose="Чужая бронь ноутбука",
        )

        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"), {"equipment": str(self.eq1.pk)})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Моя бронь ноутбука")
        self.assertNotContains(response, "Моя бронь осциллографа")
        self.assertNotContains(response, "Чужая бронь ноутбука")

    def test_filter_by_start_date_isolates_matching_date_and_owner(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Занятие 15 ноября",
        )
        Reservation.objects.create(
            equipment=self.eq2,
            user=self.owner,
            start=self.day2,
            end=self.day2 + timedelta(hours=1),
            purpose="Занятие 18 ноября",
        )
        Reservation.objects.create(
            equipment=self.eq2,
            user=self.other,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Чужое занятие 15 ноября",
        )

        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"), {"start_date": "2026-11-15"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Занятие 15 ноября")
        self.assertNotContains(response, "Занятие 18 ноября")
        self.assertNotContains(response, "Чужое занятие 15 ноября")

    def test_invalid_filter_date_does_not_crash_server(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_list"), {"start_date": "not-a-date"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Некорректный формат даты фильтра")

    # --- Задание 3: Негативные проверки HTTP и бизнес-валидации ---

    def test_http_invalid_interval_does_not_save_and_shows_error(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-11-20T14:00",
                "end": "2026-11-20T12:00",
                "purpose": "Некорректный интервал",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Окончание должно быть позже начала")
        self.assertEqual(Reservation.objects.count(), 0)

    def test_http_overlapping_reservation_does_not_save_and_shows_error(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=2),
            purpose="Занятый слот",
            confirmed=True,
        )
        self.client.force_login(self.other)
        response = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-11-15T11:00",
                "end": "2026-11-15T13:00",
                "purpose": "Конфликтная попытка",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Выбранное оборудование уже забронировано")
        self.assertEqual(Reservation.objects.count(), 1)

    def test_delete_via_get_is_rejected_and_record_remains(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Не удалять через GET",
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_delete", args=[item.pk]))
        self.assertEqual(response.status_code, 405)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_cancel_via_get_is_rejected_and_record_remains(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Не отменять через GET",
        )
        self.client.force_login(self.owner)
        response = self.client.get(reverse("reservation_cancel", args=[item.pk]))
        self.assertEqual(response.status_code, 405)
        item.refresh_from_db()
        self.assertTrue(item.confirmed)

    def test_other_user_cannot_post_edit_or_delete_foreign_reservation(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.owner,
            start=self.day1,
            end=self.day1 + timedelta(hours=1),
            purpose="Личная запись",
        )
        self.client.force_login(self.other)
        edit_resp = self.client.post(
            reverse("reservation_edit", args=[item.pk]),
            {
                "equipment": self.eq1.pk,
                "start": "2026-11-15T10:00",
                "end": "2026-11-15T11:00",
                "purpose": "Подмена цели",
            },
        )
        del_resp = self.client.post(reverse("reservation_delete", args=[item.pk]))
        self.assertEqual(edit_resp.status_code, 404)
        self.assertEqual(del_resp.status_code, 404)
        item.refresh_from_db()
        self.assertEqual(item.purpose, "Личная запись")
