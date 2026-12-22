"""
Базовый класс модульных тестов ИС «EventPlanner».

Обеспечивает создание изолированной временной базы данных SQLite перед
каждым тестом и автоматическое удаление временных файлов после его завершения.
"""

import os
import sys
import tempfile
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from database import EventPlannerDB


class BaseEventPlannerTestCase(unittest.TestCase):
    """Базовый тестовый класс с изолированной временной базой данных.

    Attributes:
        temp_dir (tempfile.TemporaryDirectory): Временный каталог теста.
        db_path (str): Путь к временному файлу SQLite.
        db (EventPlannerDB): Экземпляр фасада БД для текущего теста.
    """

    def setUp(self) -> None:
        """Создаёт временный каталог и разворачивает чистую демонстрационную БД."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_event_planner.db")
        self.db = EventPlannerDB(self.db_path)

    def tearDown(self) -> None:
        """Освобождает ресурсы и удаляет временный каталог с файлом БД."""
        self.temp_dir.cleanup()
