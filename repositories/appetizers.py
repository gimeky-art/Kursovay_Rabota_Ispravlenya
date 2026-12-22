"""
Репозиторий для работы с меню стартовых закусок (таблица appetizers) в ИС «EventPlanner».
"""

from typing import Any, Dict, List, Optional

from repositories.base import BaseRepository


class AppetizerRepository(BaseRepository):
    """Репозиторий управления каталогом стартовых закусок."""

    def get_all(
        self,
        available_only: bool = False,
        category: str = "",
    ) -> List[Dict[str, Any]]:
        """Получает список позиций меню стартовых закусок с возможностью фильтрации.

        Args:
            available_only (bool, optional): Если ``True``, возвращаются только
                доступные для заказа позиции (``is_available = 1``). По умолчанию ``False``.
            category (str, optional): Название категории для фильтрации. Если
                пустая строка или ``"Все категории"`` (по умолчанию), фильтр не применяется.

        Returns:
            List[Dict[str, Any]]: Список словарей с полями таблицы ``appetizers``
            (``appetizer_id``, ``name``, ``category``, ``weight_grams``, ``price``,
            ``is_available``), отсортированный по категории и названию.
        """
        clauses: List[str] = []
        params: List[Any] = []
        if available_only:
            clauses.append("is_available = 1")
        if category and category != "Все категории":
            clauses.append("category = ?")
            params.append(category)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._fetch_all(
            f"SELECT * FROM appetizers {where} ORDER BY category, name",
            tuple(params),
        )

    def get_by_id(self, appetizer_id: int) -> Optional[Dict[str, Any]]:
        """Получает одну позицию меню закусок по её идентификатору.

        Args:
            appetizer_id (int): Уникальный идентификатор закуски (``appetizer_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь с данными закуски или ``None``,
            если позиция не найдена.
        """
        return self._fetch_one(
            "SELECT * FROM appetizers WHERE appetizer_id = ?",
            (int(appetizer_id),),
        )

    def add(
        self,
        name: str,
        category: str,
        weight_grams: int,
        price: float,
        is_available: int = 1,
    ) -> int:
        """Добавляет новую стартовую закуску в меню.

        Args:
            name (str): Уникальное наименование блюда (не короче 2 символов).
            category (str): Категория меню (одно из 5 допустимых значений CHECK).
            weight_grams (int): Выход одной порции в граммах (> 0).
            price (float): Стоимость одной порции в рублях (> 0).
            is_available (int, optional): Признак доступности (1 — в меню,
                0 — в архиве). По умолчанию 1.

        Returns:
            int: Присвоенный идентификатор новой закуски (``appetizer_id``).

        Raises:
            ValueError: При некорректных числовых параметрах.
            sqlite3.IntegrityError: При дублировании названия, недопустимой
                категории или нарушении ограничений CHECK.
        """
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO appetizers (name, category, weight_grams, price, is_available)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    category,
                    int(weight_grams),
                    float(price),
                    int(is_available),
                ),
            )
            return int(cur.lastrowid)

    def update(
        self,
        appetizer_id: int,
        name: str,
        category: str,
        weight_grams: int,
        price: float,
        is_available: int = 1,
    ) -> None:
        """Обновляет параметры существующей позиции меню закусок.

        Args:
            appetizer_id (int): Идентификатор редактируемой закуски.
            name (str): Обновлённое уникальное наименование.
            category (str): Обновлённая категория блюда.
            weight_grams (int): Новый выход порции в граммах (> 0).
            price (float): Новая цена порции в рублях (> 0).
            is_available (int, optional): Признак доступности (0 или 1).
                По умолчанию 1.

        Raises:
            ValueError: При некорректных числовых параметрах.
            sqlite3.IntegrityError: При нарушении ограничений целостности БД.
        """
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE appetizers
                SET name = ?, category = ?, weight_grams = ?, price = ?, is_available = ?
                WHERE appetizer_id = ?
                """,
                (
                    name.strip(),
                    category,
                    int(weight_grams),
                    float(price),
                    int(is_available),
                    int(appetizer_id),
                ),
            )

    def delete(self, appetizer_id: int) -> None:
        """Удаляет позицию меню закусок из базы данных.

        Args:
            appetizer_id (int): Идентификатор удаляемой закуски.

        Raises:
            sqlite3.IntegrityError: Если закуска включена хотя бы в один заказ
                в таблице ``order_appetizers`` (``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM appetizers WHERE appetizer_id = ?",
                (int(appetizer_id),),
            )
