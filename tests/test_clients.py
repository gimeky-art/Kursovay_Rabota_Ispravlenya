"""
Модульные тесты для репозитория заказчиков ``ClientRepository``.
"""

import sqlite3

from tests.base_test import BaseEventPlannerTestCase


class TestClientRepository(BaseEventPlannerTestCase):
    """Тесты CRUD-операций, поиска и ограничений целостности таблицы ``clients``."""

    def test_get_all_returns_sorted_seed_clients(self) -> None:
        """Проверяет загрузку демо-клиентов и сортировку по ФИО."""
        clients = self.db.clients.get_all()
        self.assertEqual(len(clients), 8)
        names = [c["full_name"] for c in clients]
        self.assertEqual(names, sorted(names))

    def test_search_by_name_phone_and_organization(self) -> None:
        """Проверяет фильтрацию клиентов по ФИО, телефону и организации."""
        by_name = self.db.clients.get_all("Соколова")
        self.assertEqual(len(by_name), 1)
        self.assertEqual(by_name[0]["organization"], "ООО «Волга-Софт»")

        by_org = self.db.clients.get_all("АвиаСервис")
        self.assertEqual(len(by_org), 1)

        by_phone = self.db.clients.get_all("774-03-92")
        self.assertEqual(len(by_phone), 1)

    def test_add_get_update_delete_lifecycle(self) -> None:
        """Проверяет полный жизненный цикл записи заказчика (CRUD)."""
        cid = self.db.clients.add(
            full_name="Петров Сергей Иванович",
            phone="+7 (999) 111-22-33",
            email="petrov@example.ru",
            organization="ООО «Тест»",
        )
        created = self.db.clients.get_by_id(cid)
        self.assertIsNotNone(created)
        self.assertEqual(created["full_name"], "Петров Сергей Иванович")
        self.assertEqual(created["organization"], "ООО «Тест»")

        self.db.clients.update(
            client_id=cid,
            full_name="Петров Сергей Иванович (обн.)",
            phone="+7 (999) 111-22-44",
            email="",
            organization="",
        )
        updated = self.db.clients.get_by_id(cid)
        self.assertEqual(updated["phone"], "+7 (999) 111-22-44")
        self.assertIsNone(updated["email"])
        self.assertIsNone(updated["organization"])

        self.db.clients.delete(cid)
        self.assertIsNone(self.db.clients.get_by_id(cid))

    def test_duplicate_phone_raises_integrity_error(self) -> None:
        """Проверяет запрет добавления клиента с уже существующим телефоном."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.clients.add("Дубль Клиент", "+7 (910) 451-22-10")

    def test_short_name_or_phone_raises_integrity_error(self) -> None:
        """Проверяет ограничения CHECK на минимальную длину ФИО и телефона."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.clients.add("А", "+7 (999) 000-00-01")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.clients.add("Иванов Иван", "123")

    def test_delete_client_with_orders_restricted(self) -> None:
        """Проверяет запрет удаления клиента, у которого есть заказы."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.clients.delete(1)
