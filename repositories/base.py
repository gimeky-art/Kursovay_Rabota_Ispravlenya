"""
Базовый класс репозитория для слоя доступа к данным ИС «EventPlanner».

Реализует основу паттерна «Репозиторий» (Repository) с внедрением зависимости
подключения к базе данных (Dependency Injection).
"""

import sqlite3
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

if TYPE_CHECKING:
    from database import DatabaseConnection


class BaseRepository:
    """Базовый репозиторий для работы с таблицами SQLite.

    Предоставляет дочерним репозиториям унифицированные защищённые методы
    для получения подключения и выполнения SQL-запросов на чтение данных.

    Attributes:
        _db (DatabaseConnection): Объект управления подключениями к БД SQLite.
    """

    def __init__(self, db_connection: "DatabaseConnection") -> None:
        """Инициализирует репозиторий с переданным подключением к базе данных.

        Args:
            db_connection (DatabaseConnection): Экземпляр менеджера подключений
                к базе данных SQLite.
        """
        self._db = db_connection

    def _connect(self) -> sqlite3.Connection:
        """Создаёт и возвращает новое соединение с базой данных SQLite.

        В соединении автоматически активируется проверка внешних ключей
        (PRAGMA foreign_keys = ON) и фабрика строк sqlite3.Row.

        Returns:
            sqlite3.Connection: Активное подключение к базе данных.
        """
        return self._db.connect()

    def _fetch_all(
        self,
        sql: str,
        params: Tuple[Any, ...] = (),
    ) -> List[Dict[str, Any]]:
        """Выполняет SELECT-запрос и возвращает все найденные строки как словари.

        Args:
            sql (str): Текст параметризованного SQL-запроса.
            params (Tuple[Any, ...], optional): Кортеж параметров запроса.
                По умолчанию пустой кортеж.

        Returns:
            List[Dict[str, Any]]: Список словарей, где ключи соответствуют
            именам столбцов результата выборки.
        """
        return self._db.fetch_all(sql, params)

    def _fetch_one(
        self,
        sql: str,
        params: Tuple[Any, ...] = (),
    ) -> Optional[Dict[str, Any]]:
        """Выполняет SELECT-запрос и возвращает первую найденную строку.

        Args:
            sql (str): Текст параметризованного SQL-запроса.
            params (Tuple[Any, ...], optional): Кортеж параметров запроса.
                По умолчанию пустой кортеж.

        Returns:
            Optional[Dict[str, Any]]: Словарь с данными записи или None,
            если по условию запроса ничего не найдено.
        """
        return self._db.fetch_one(sql, params)
