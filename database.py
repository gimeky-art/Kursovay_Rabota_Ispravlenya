"""
Модуль подключения к базе данных и фасад слоя данных ИС «EventPlanner».

Содержит два класса с чётким разделением ответственности:
- ``DatabaseConnection`` — низкоуровневое управление подключениями SQLite,
  инициализацией схемы и выполнением общих SELECT-запросов.
- ``EventPlannerDB`` — реализация паттерна «Фасад» (Facade), объединяющая
  предметные репозитории (клиенты, залы, ведущие, закуски, жанры, заказы)
  с внедрением общей зависимости подключения (Dependency Injection).
"""

import os
import sqlite3
import sys
from typing import Any, Dict, List, Optional, Tuple

from repositories import (
    AppetizerRepository,
    ClientRepository,
    HallRepository,
    HostRepository,
    MusicGenreRepository,
    OrderRepository,
)


def _get_app_dir() -> str:
    """Возвращает каталог размещения приложения для хранения файла БД.

    Корректно определяет рабочую директорию как при обычном запуске скрипта
    Python (``.py`` / ``.pyw``), так и при запуске собранного ``.exe`` (PyInstaller).

    Returns:
        str: Абсолютный путь к каталогу приложения.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def _get_resource_path(filename: str) -> str:
    """Определяет путь к встроенному ресурсному файлу (``schema.sql``, ``seed_data.sql``).

    Args:
        filename (str): Имя файла ресурса.

    Returns:
        str: Абсолютный путь к файлу ресурса (в каталоге исходников или во
        временной распаковке ``sys._MEIPASS`` для PyInstaller).
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.join(sys._MEIPASS, filename)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), filename)


BASE_DIR = _get_app_dir()
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "event_planner.db")
SCHEMA_PATH = _get_resource_path("schema.sql")
SEED_PATH = _get_resource_path("seed_data.sql")


class DatabaseConnection:
    """Менеджер подключений и жизненного цикла локальной базы данных SQLite 3.

    Отвечает за создание соединений с включённым контролем внешних ключей,
    первичное развёртывание структуры БД по ``schema.sql``, начальное
    заполнение из ``seed_data.sql`` и выполнение общих запросов на чтение.

    Attributes:
        db_path (str): Путь к файлу базы данных SQLite.
        schema_path (str): Путь к DDL-скрипту создания структуры БД.
        seed_path (str): Путь к SQL-скрипту демонстрационных данных.
    """

    def __init__(
        self,
        db_path: str = DEFAULT_DB_PATH,
        schema_path: str = SCHEMA_PATH,
        seed_path: str = SEED_PATH,
    ) -> None:
        """Инициализирует менеджер подключений и разворачивает БД при необходимости.

        Args:
            db_path (str, optional): Путь к файлу SQLite. По умолчанию
                ``event_planner.db`` в каталоге приложения.
            schema_path (str, optional): Путь к скрипту схемы БД. По умолчанию
                ``SCHEMA_PATH``.
            seed_path (str, optional): Путь к скрипту начальных данных.
                По умолчанию ``SEED_PATH``.
        """
        self.db_path = db_path
        self.schema_path = schema_path
        self.seed_path = seed_path
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        """Открывает новое соединение с базой данных SQLite.

        В каждом соединении устанавливается ``row_factory = sqlite3.Row``
        и активируется директива ``PRAGMA foreign_keys = ON``.

        Returns:
            sqlite3.Connection: Готовое к работе подключение к БД.
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialize(self) -> None:
        """Применяет схему БД и при первом создании заполняет её демо-данными.

        Если файл БД отсутствует или пуст, после выполнения ``schema.sql``
        автоматически запускается ``seed_data.sql`` (при наличии файла).
        """
        is_new = not os.path.exists(self.db_path) or os.path.getsize(self.db_path) == 0
        with self.connect() as conn:
            with open(self.schema_path, "r", encoding="utf-8") as f:
                conn.executescript(f.read())
            if is_new:
                count = conn.execute("SELECT COUNT(*) FROM halls").fetchone()[0]
                if count == 0 and os.path.exists(self.seed_path):
                    with open(self.seed_path, "r", encoding="utf-8") as f:
                        conn.executescript(f.read())

    def reset_demo_data(self) -> None:
        """Удаляет текущий файл БД и пересоздаёт его с исходными демо-данными."""
        if os.path.exists(self.db_path):
            os.remove(self.db_path)
        self.initialize()

    def fetch_all(
        self,
        sql: str,
        params: Tuple[Any, ...] = (),
    ) -> List[Dict[str, Any]]:
        """Выполняет SELECT-запрос и возвращает список словарей.

        Args:
            sql (str): Текст SQL-запроса.
            params (Tuple[Any, ...], optional): Параметры подготовленного запроса.
                По умолчанию пустой кортеж.

        Returns:
            List[Dict[str, Any]]: Список строк выборки в формате словарей.
        """
        with self.connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def fetch_one(
        self,
        sql: str,
        params: Tuple[Any, ...] = (),
    ) -> Optional[Dict[str, Any]]:
        """Выполняет SELECT-запрос и возвращает первую строку как словарь.

        Args:
            sql (str): Текст SQL-запроса.
            params (Tuple[Any, ...], optional): Параметры подготовленного запроса.
                По умолчанию пустой кортеж.

        Returns:
            Optional[Dict[str, Any]]: Словарь с данными первой строки или ``None``.
        """
        with self.connect() as conn:
            row = conn.execute(sql, params).fetchone()
            return dict(row) if row else None


class EventPlannerDB:
    """Фасад (Facade) слоя доступа к данным информационной системы «EventPlanner».

    Инкапсулирует инициализацию общего подключения ``DatabaseConnection`` и
    предоставляет структурированный доступ к специализированным репозиториям
    каждой предметной сущности.

    Attributes:
        connection (DatabaseConnection): Менеджер подключений SQLite.
        clients (ClientRepository): Репозиторий работы с заказчиками.
        halls (HallRepository): Репозиторий работы с залами и схемами рассадки.
        hosts (HostRepository): Репозиторий работы с ведущими мероприятий.
        appetizers (AppetizerRepository): Репозиторий меню стартовых закусок.
        music_genres (MusicGenreRepository): Репозиторий музыкальных жанров.
        orders (OrderRepository): Репозиторий управления заказами вечеров.
    """

    def __init__(self, db_path: str = DEFAULT_DB_PATH) -> None:
        """Создаёт фасад БД и внедряет общее подключение во все репозитории.

        Args:
            db_path (str, optional): Путь к файлу базы данных SQLite.
                По умолчанию ``DEFAULT_DB_PATH``.
        """
        self.connection = DatabaseConnection(db_path=db_path)
        self.clients = ClientRepository(self.connection)
        self.halls = HallRepository(self.connection)
        self.hosts = HostRepository(self.connection)
        self.appetizers = AppetizerRepository(self.connection)
        self.music_genres = MusicGenreRepository(self.connection)
        self.orders = OrderRepository(self.connection)

    @property
    def db_path(self) -> str:
        """Возвращает путь к активному файлу базы данных.

        Returns:
            str: Абсолютный или относительный путь к файлу ``.db``.
        """
        return self.connection.db_path

    def reset_demo_data(self) -> None:
        """Пересоздаёт базу данных с исходными демонстрационными записями."""
        self.connection.reset_demo_data()
