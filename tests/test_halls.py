"""
Модульные тесты для репозитория банкетных залов и рассадок ``HallRepository``.
"""

import sqlite3
from datetime import date, timedelta

from tests.base_test import BaseEventPlannerTestCase


class TestHallRepository(BaseEventPlannerTestCase):
    """Тесты операций с залами, схемами рассадки и подбором свободных площадок."""

    def test_get_all_and_active_only_filter(self) -> None:
        """Проверяет выборку всех залов и фильтрацию только активных."""
        all_halls = self.db.halls.get_all()
        self.assertEqual(len(all_halls), 5)

        hid = self.db.halls.add("Архивный зал", "ул. Тестовая, 1", 40, 15000, is_active=0)
        self.assertEqual(len(self.db.halls.get_all(active_only=False)), 6)
        self.assertEqual(len(self.db.halls.get_all(active_only=True)), 5)
        self.db.halls.delete(hid)

    def test_hall_crud_lifecycle(self) -> None:
        """Проверяет создание, чтение, обновление и удаление банкетного зала."""
        hid = self.db.halls.add("Зал «Панорама»", "Набережная, 5", 90, 38000, "Вид на Волгу")
        hall = self.db.halls.get_by_id(hid)
        self.assertIsNotNone(hall)
        self.assertEqual(hall["max_capacity"], 90)

        self.db.halls.update(hid, "Зал «Панорама+»", "Набережная, 5А", 100, 40000, "Обновлено", 1)
        updated = self.db.halls.get_by_id(hid)
        self.assertEqual(updated["name"], "Зал «Панорама+»")
        self.assertEqual(updated["max_capacity"], 100)

        self.db.halls.delete(hid)
        self.assertIsNone(self.db.halls.get_by_id(hid))

    def test_delete_hall_with_orders_restricted(self) -> None:
        """Проверяет запрет удаления зала, задействованного в заказах."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.halls.delete(1)

    def test_seating_layouts_and_hall_layouts_crud(self) -> None:
        """Проверяет работу со справочником рассадок и привязкой их к залу."""
        new_layout_id = self.db.halls.add_seating_layout("Театральная", "Ряды кресел к сцене")
        layouts = self.db.halls.get_seating_layouts()
        self.assertTrue(any(lt["layout_id"] == new_layout_id for lt in layouts))

        hl_id = self.db.halls.add_hall_layout(
            hall_id=2, layout_id=new_layout_id, min_guests=10, max_guests=55, tables_count=5
        )
        self.db.halls.update_hall_layout(hl_id, min_guests=12, max_guests=58, tables_count=6)
        hall2_layouts = self.db.halls.get_hall_layouts(hall_id=2)
        matched = [r for r in hall2_layouts if r["hall_layout_id"] == hl_id]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["max_guests"], 58)
        self.assertEqual(matched[0]["tables_count"], 6)

        self.db.halls.delete_hall_layout(hl_id)
        after = [r for r in self.db.halls.get_hall_layouts(hall_id=2) if r["hall_layout_id"] == hl_id]
        self.assertEqual(len(after), 0)

    def test_trigger_t1_layout_exceeds_hall_capacity(self) -> None:
        """Проверяет триггер Т1: max_guests схемы не может превышать вместимость зала."""
        # Каминный зал (hall_id=3) имеет вместимость 35 чел.
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.halls.add_hall_layout(hall_id=3, layout_id=2, min_guests=10, max_guests=40, tables_count=4)

    def test_get_available_halls_and_matching_layouts(self) -> None:
        """Проверяет подбор свободных залов и фильтрацию занятых слотов."""
        # Заказ №5 занимает hall_id=1 на дату +7 дней с 18:00 до 23:30
        busy_date = (date.today() + timedelta(days=7)).strftime("%Y-%m-%d")

        avail_70 = self.db.halls.get_available(busy_date, "19:00", "22:00", guests_count=70)
        avail_ids = {h["hall_id"] for h in avail_70}
        self.assertNotIn(1, avail_ids)  # Занят заказом №5
        self.assertIn(4, avail_ids)     # Лофт «Атмосфера» (до 80) свободен
        self.assertIn(5, avail_ids)     # Гранд-холл «Аврора» (до 160) свободен

        # При редактировании заказа №5 (exclude_order_id=5) зал №1 снова доступен
        avail_edit = self.db.halls.get_available(
            busy_date, "19:00", "22:00", guests_count=70, exclude_order_id=5
        )
        self.assertIn(1, {h["hall_id"] for h in avail_edit})

        # Проверка подбора схем рассадки под число гостей
        layouts_115 = self.db.halls.get_matching_layouts(hall_id=1, guests_count=115)
        self.assertEqual(len(layouts_115), 1)
        self.assertEqual(layouts_115[0]["layout_name"], "Фуршетная")
