# ЛР №2: Автоматизированное тестирование Django-приложения и REST API

- **Дисциплина:** Структура программного обеспечения и базы данных
- **Выполнил:** Власов Дмитрий (гр. М3О-236БВ-25)

## Связь с ЛР №1
Проект напрямую расширяет модуль `booking` из ЛР №1:
- добавлен пакет Django-тестов `src/booking/tests/` (`test_models.py`, `test_views.py`, `test_api.py`, всего 26 автотестов);
- добавлен контрольный read-only эндпоинт `MyReservationsAPI` в `src/booking/api.py` (`GET /booking/api/reservations/`) с библиотекой `djangorestframework`.

## Структура проекта
- `src/` — Django-проект из ЛР №1 с добавленным REST API (`booking/api.py`) и пакетом `booking/tests/`
- `tests/` — запускатель `test_django_suite.py` для комплексной проверки
- `docs/` — отчёт по ГОСТ 7.32-2017
- `screenshots/` — снимки запуска тестов, фиксации дефекта и ответа REST API

## Быстрый запуск тестов
```bash
pip install -r requirements.txt
cd src
python manage.py check
python manage.py showmigrations booking
python manage.py test booking.tests -v 2
```

Запуск отдельных модулей тестов:
```bash
python manage.py test booking.tests.test_models -v 2
python manage.py test booking.tests.test_views -v 2
python manage.py test booking.tests.test_api -v 2
```

## Репозиторий
Исходный код проекта размещён на GitHub: https://github.com/vlasovdima/lr-2-spoibd-testirovanie-django-i-api
