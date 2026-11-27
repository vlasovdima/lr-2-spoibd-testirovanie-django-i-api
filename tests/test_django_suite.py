"""Обёртка запуска всего набора Django-тестов ЛР №2 из корневой папки tests/."""

import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"


def test_django_booking_suite_passes():
    """Запускает стандартный test runner Django для пакета booking.tests."""
    res = subprocess.run(
        [sys.executable, "manage.py", "test", "booking.tests", "-v", "2"],
        cwd=SRC_DIR,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    assert res.returncode == 0, f"Django tests failed:\n{res.stdout}\n{res.stderr}"
    assert "Ran 26 tests" in res.stderr or "Ran 26 tests" in res.stdout


if __name__ == "__main__":
    test_django_booking_suite_passes()
    print("ALL 26 DJANGO TESTS PASSED")
