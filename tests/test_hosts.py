"""
Модульные тесты для репозитория ведущих ``HostRepository``.
"""

import sqlite3
from datetime import date, timedelta

from tests.base_test import BaseEventPlannerTestCase


class TestHostRepository(BaseEventPlannerTestCase):
    """Тесты CRUD-операций и проверки свободных слотов ведущих."""

    def test_get_all_and_active_only(self) -> None:
        """Проверяет получение всех ведущих и фильтрацию по признаку активности."""
        self.assertEqual(len(self.db.hosts.get_all()), 6)
        inactive_id = self.db.hosts.add("Неактивный Ведущий", "+7 (999) 222-33-44", 2, 12000, is_active=0)
        self.assertEqual(len(self.db.hosts.get_all(active_only=False)), 7)
        self.assertEqual(len(self.db.hosts.get_all(active_only=True)), 6)
        self.db.hosts.delete(inactive_id)

    def test_host_crud_lifecycle(self) -> None:
        """Проверяет добавление, чтение, обновление и удаление ведущего."""
        hid = self.db.hosts.add(
            full_name="Смирнов Олег Андреевич",
            phone="+7 (999) 555-66-77",
            experience_years=5,
            fee=21000,
            specialization="Квизы и корпоративы",
        )
        host = self.db.hosts.get_by_id(hid)
        self.assertIsNotNone(host)
        self.assertEqual(host["fee"], 21000)

        self.db.hosts.update(hid, "Смирнов Олег Андреевич", "+7 (999) 555-66-77", 6, 23000, "Гала-ужины", 1)
        updated = self.db.hosts.get_by_id(hid)
        self.assertEqual(updated["experience_years"], 6)
        self.assertEqual(updated["fee"], 23000)

        self.db.hosts.delete(hid)
        self.assertIsNone(self.db.hosts.get_by_id(hid))

    def test_get_available_hosts_excludes_busy_and_allows_cancelled(self) -> None:
        """Проверяет фильтрацию занятых ведущих и игнорирование отменённых заказов."""
        # Заказ №5 (+7 дней, 18:00-23:30) занимает host_id=1
        busy_date = (date.today() + timedelta(days=7)).strftime("%Y-%m-%d")
        avail = self.db.hosts.get_available(busy_date, "19:00", "21:00")
        self.assertNotIn(1, {h["host_id"] for h in avail})

        # При исключении заказа №5 ведущий №1 доступен
        avail_edit = self.db.hosts.get_available(busy_date, "19:00", "21:00", exclude_order_id=5)
        self.assertIn(1, {h["host_id"] for h in avail_edit})

        # Заказ №10 (+12 дней, 17:00-21:00) отменён, поэтому host_id=3 должен быть свободен
        cancelled_date = (date.today() + timedelta(days=12)).strftime("%Y-%m-%d")
        avail_12 = self.db.hosts.get_available(cancelled_date, "17:30", "20:30")
        self.assertIn(3, {h["host_id"] for h in avail_12})
        # А host_id=2 занят подтверждённым заказом №6 (16:00-21:30)
        self.assertNotIn(2, {h["host_id"] for h in avail_12})

    def test_delete_host_with_orders_restricted(self) -> None:
        """Проверяет запрет удаления ведущего, назначенного в заказах."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.hosts.delete(1)
