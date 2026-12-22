"""
Модульные тесты для репозиториев ``AppetizerRepository`` и ``MusicGenreRepository``.
"""

import sqlite3

from tests.base_test import BaseEventPlannerTestCase


class TestAppetizerAndGenreRepositories(BaseEventPlannerTestCase):
    """Тесты меню стартовых закусок и справочника музыкальных жанров."""

    def test_appetizer_filters_by_availability_and_category(self) -> None:
        """Проверяет фильтрацию закусок по доступности и категории."""
        all_items = self.db.appetizers.get_all()
        avail_items = self.db.appetizers.get_all(available_only=True)
        self.assertEqual(len(all_items), 14)
        self.assertEqual(len(avail_items), 13)  # Позиция #14 в архиве

        salads = self.db.appetizers.get_all(category="Салаты")
        self.assertEqual(len(salads), 2)
        self.assertTrue(all(a["category"] == "Салаты" for a in salads))

    def test_appetizer_crud_and_check_constraints(self) -> None:
        """Проверяет CRUD закусок и срабатывание ограничений CHECK."""
        aid = self.db.appetizers.add("Брускетта с лососем", "Канапе и брускетты", 130, 560, 1)
        item = self.db.appetizers.get_by_id(aid)
        self.assertIsNotNone(item)
        self.assertEqual(item["price"], 560)

        self.db.appetizers.update(aid, "Брускетта с форелью", "Канапе и брускетты", 140, 590, 0)
        updated = self.db.appetizers.get_by_id(aid)
        self.assertEqual(updated["is_available"], 0)
        self.assertEqual(updated["price"], 590)

        self.db.appetizers.delete(aid)
        self.assertIsNone(self.db.appetizers.get_by_id(aid))

        # Недопустимая категория и отрицательная цена
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.appetizers.add("Десерт", "Несуществующая категория", 100, 300)
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.appetizers.add("Нулевая цена", "Салаты", 100, 0)

    def test_delete_used_appetizer_restricted(self) -> None:
        """Проверяет запрет удаления закуски, включённой в заказы."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.appetizers.delete(1)

    def test_music_genres_crud_and_restriction(self) -> None:
        """Проверяет добавление, удаление и защиту используемых жанров."""
        initial_count = len(self.db.music_genres.get_all())
        self.assertEqual(initial_count, 10)

        gid = self.db.music_genres.add("Синтвейв")
        self.assertEqual(len(self.db.music_genres.get_all()), initial_count + 1)

        with self.assertRaises(sqlite3.IntegrityError):
            self.db.music_genres.add("Синтвейв")

        self.db.music_genres.delete(gid)
        self.assertEqual(len(self.db.music_genres.get_all()), initial_count)

        # Жанр #1 используется в заказах
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.music_genres.delete(1)
