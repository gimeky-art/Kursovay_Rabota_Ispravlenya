"""
Модульные тесты для ``OrderRepository``, транзакций и всех серверных триггеров БД.
"""

import sqlite3
from datetime import date, timedelta

from tests.base_test import BaseEventPlannerTestCase


class TestOrderRepositoryAndTriggers(BaseEventPlannerTestCase):
    """Тесты полного жизненного цикла заказа и бизнес-правил SQL-триггеров Т2–Т6."""

    def _future_date(self, days: int = 45) -> str:
        """Формирует строковую дату в будущем на указанное число дней."""
        return (date.today() + timedelta(days=days)).strftime("%Y-%m-%d")

    def _past_date(self, days: int = 5) -> str:
        """Формирует строковую дату в прошлом на указанное число дней."""
        return (date.today() - timedelta(days=days)).strftime("%Y-%m-%d")

    def test_get_all_filters_by_status_and_search(self) -> None:
        """Проверяет фильтрацию реестра заказов по статусу и строке поиска."""
        self.assertEqual(len(self.db.orders.get_all()), 10)
        self.assertEqual(len(self.db.orders.get_all(status_filter="Подтверждён")), 5)
        self.assertEqual(len(self.db.orders.get_all(status_filter="Завершён")), 4)
        self.assertEqual(len(self.db.orders.get_all(status_filter="Отменён")), 1)

        found = self.db.orders.get_all(search="ТехноПром")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["order_id"], 5)

    def test_save_edit_status_and_cascade_delete(self) -> None:
        """Проверяет создание, детализацию, редактирование, смену статуса и удаление заказа."""
        ev_date = self._future_date(60)
        oid = self.db.orders.save(
            client_id=1,
            hall_id=1,
            hall_layout_id=1,
            host_id=1,
            event_title="Юнитный корпоратив",
            event_date=ev_date,
            start_time="18:00",
            end_time="22:00",
            guests_count=60,
            status="Подтверждён",
            notes="Первичное примечание",
            appetizers=[(1, 30, 420.0), (4, 5, 1150.0)],
            genre_ids=[1, 2, 2],  # Дубль жанра должен схлопнуться
            preferred_artists="Daft Punk",
            unwanted_music="Шансон",
            dj_notes="Спокойный фон",
        )

        details = self.db.orders.get_full_details(oid)
        self.assertIsNotNone(details)
        self.assertEqual(details["guests_count"], 60)
        self.assertEqual(len(details["appetizers"]), 2)
        self.assertEqual(len(details["genres"]), 2)
        # Аренда 45000 + Ведущий 25000 + (30*420 + 5*1150 = 18350) = 88350
        self.assertAlmostEqual(details["total_cost"], 88350.0, places=2)

        # Редактирование существующего заказа
        self.db.orders.save(
            client_id=1,
            hall_id=1,
            hall_layout_id=1,
            host_id=1,
            event_title="Юнитный корпоратив (обн.)",
            event_date=ev_date,
            start_time="18:00",
            end_time="22:30",
            guests_count=70,
            status="Подтверждён",
            notes="Обновлено",
            appetizers=[(1, 40, 420.0)],
            genre_ids=[3],
            preferred_artists="ABBA",
            unwanted_music="Металл",
            dj_notes="Танцы",
            order_id=oid,
        )
        updated = self.db.orders.get_full_details(oid)
        self.assertEqual(updated["guests_count"], 70)
        self.assertEqual(len(updated["appetizers"]), 1)
        self.assertEqual([g["genre_id"] for g in updated["genres"]], [3])

        # Смена статусов
        self.db.orders.update_status(oid, "Отменён")
        self.assertEqual(self.db.orders.get_status_info(oid)["status"], "Отменён")
        self.db.orders.update_status(oid, "Завершён")
        self.assertEqual(self.db.orders.get_status_info(oid)["status"], "Завершён")

        # Каскадное удаление
        self.db.orders.delete(oid)
        self.assertIsNone(self.db.orders.get_full_details(oid))
        self.assertEqual(
            self.db.connection.fetch_all("SELECT * FROM order_appetizers WHERE order_id = ?", (oid,)),
            [],
        )

    def test_client_side_date_and_time_validation(self) -> None:
        """Проверяет валидацию формата даты, времени и интервала в ``OrderRepository.save``."""
        base_kwargs = dict(
            client_id=1, hall_id=1, hall_layout_id=1, host_id=1,
            event_title="Тест формата", event_date=self._future_date(50),
            start_time="18:00", end_time="22:00", guests_count=50,
            status="Подтверждён", notes="", appetizers=[], genre_ids=[],
            preferred_artists="", unwanted_music="", dj_notes="",
        )

        with self.assertRaises(ValueError):
            self.db.orders.save(**{**base_kwargs, "event_date": "25.12.2026"})

        with self.assertRaises(ValueError):
            self.db.orders.save(**{**base_kwargs, "start_time": "25:99"})

        with self.assertRaises(ValueError):
            self.db.orders.save(**{**base_kwargs, "start_time": "22:00", "end_time": "18:00"})

    def test_trigger_t2_past_date_forbidden(self) -> None:
        """Проверяет триггер Т2: запрет создания и подтверждения заказа на прошедшую дату."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(
                client_id=1, hall_id=1, hall_layout_id=1, host_id=1,
                event_title="Вчерашний вечер", event_date=self._past_date(3),
                start_time="18:00", end_time="22:00", guests_count=50,
                status="Подтверждён", notes="", appetizers=[], genre_ids=[],
                preferred_artists="", unwanted_music="", dj_notes="",
            )

        # Завершённый исторический заказ #1 нельзя вернуть в статус «Подтверждён»
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.update_status(1, "Подтверждён")

    def test_trigger_t3_capacity_and_layout_rules(self) -> None:
        """Проверяет триггер Т3: вместимость зала, принадлежность и диапазон схемы рассадки."""
        ev_date = self._future_date(55)
        common = dict(
            client_id=1, event_title="Проверка Т3", event_date=ev_date,
            start_time="18:00", end_time="22:00", status="Подтверждён",
            notes="", appetizers=[], genre_ids=[],
            preferred_artists="", unwanted_music="", dj_notes="",
        )

        # 1) Гостей больше вместимости зала (зал #3 вмещает 35)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(hall_id=3, hall_layout_id=8, host_id=1, guests_count=50, **common)

        # 2) Схема рассадки #1 принадлежит залу #1, а не залу #2
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(hall_id=2, hall_layout_id=1, host_id=1, guests_count=40, **common)

        # 3) Гостей меньше min_guests выбранной рассадки (hl_id=1 требует 30..100)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(hall_id=1, hall_layout_id=1, host_id=1, guests_count=10, **common)

    def test_triggers_t4_and_t5_hall_and_host_overlap(self) -> None:
        """Проверяет триггеры Т4 (конфликт зала) и Т5 (конфликт ведущего)."""
        ev_date = self._future_date(65)
        self.db.orders.save(
            client_id=1, hall_id=1, hall_layout_id=1, host_id=1,
            event_title="Базовый вечер", event_date=ev_date,
            start_time="18:00", end_time="22:00", guests_count=60,
            status="Подтверждён", notes="", appetizers=[], genre_ids=[],
            preferred_artists="", unwanted_music="", dj_notes="",
        )

        # Т4: тот же зал, другой ведущий, пересекающееся время
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(
                client_id=2, hall_id=1, hall_layout_id=2, host_id=2,
                event_title="Конфликт зала", event_date=ev_date,
                start_time="20:00", end_time="23:30", guests_count=50,
                status="Подтверждён", notes="", appetizers=[], genre_ids=[],
                preferred_artists="", unwanted_music="", dj_notes="",
            )

        # Т5: другой зал, тот же ведущий, пересекающееся время
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(
                client_id=2, hall_id=2, hall_layout_id=5, host_id=1,
                event_title="Конфликт ведущего", event_date=ev_date,
                start_time="19:00", end_time="23:00", guests_count=30,
                status="Подтверждён", notes="", appetizers=[], genre_ids=[],
                preferred_artists="", unwanted_music="", dj_notes="",
            )

    def test_trigger_t6_archived_appetizer_forbidden(self) -> None:
        """Проверяет триггер Т6: запрет добавления архивной закуски (is_available=0)."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.orders.save(
                client_id=1, hall_id=2, hall_layout_id=5, host_id=2,
                event_title="Архивное блюдо", event_date=self._future_date(70),
                start_time="18:00", end_time="22:00", guests_count=30,
                status="Подтверждён", notes="",
                appetizers=[(14, 5, 1450.0)],  # Закуска #14 в архиве
                genre_ids=[], preferred_artists="", unwanted_music="", dj_notes="",
            )

    def test_reset_demo_data_restores_initial_state(self) -> None:
        """Проверяет полное восстановление демонстрационных данных фасадом."""
        self.db.orders.delete(10)
        self.assertEqual(len(self.db.orders.get_all()), 9)
        self.db.reset_demo_data()
        self.assertEqual(len(self.db.orders.get_all()), 10)
