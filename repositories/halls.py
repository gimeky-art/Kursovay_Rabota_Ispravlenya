"""
Репозиторий для работы с банкетными залами и схемами рассадки в ИС «EventPlanner».

Объединяет операции над связанными таблицами ``halls``, ``seating_layouts``
и ``hall_layouts``, включая подбор свободных залов и допустимых рассадок.
"""

from typing import Any, Dict, List, Optional, Tuple

from repositories.base import BaseRepository


class HallRepository(BaseRepository):
    """Репозиторий управления банкетными залами и вариантами расстановки столов.

    Отвечает за CRUD-операции над залами, справочником схем рассадки,
    привязкой схем к залам с лимитами гостей, а также за проверку
    доступности площадок на выбранный временной интервал.
    """

    def get_all(self, active_only: bool = False) -> List[Dict[str, Any]]:
        """Получает список банкетных залов, отсортированный по названию.

        Args:
            active_only (bool, optional): Если ``True``, возвращаются только
                активные залы (``is_active = 1``). Если ``False`` (по умолчанию),
                возвращаются все залы независимо от статуса активности.

        Returns:
            List[Dict[str, Any]]: Список словарей с полями таблицы ``halls``
            (``hall_id``, ``name``, ``address``, ``max_capacity``, ``base_price``,
            ``description``, ``is_active``).
        """
        where = "WHERE is_active = 1" if active_only else ""
        return self._fetch_all(f"SELECT * FROM halls {where} ORDER BY name")

    def get_by_id(self, hall_id: int) -> Optional[Dict[str, Any]]:
        """Получает данные одного банкетного зала по его идентификатору.

        Args:
            hall_id (int): Уникальный идентификатор зала (``hall_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь с параметрами зала или ``None``,
            если зал не найден.
        """
        return self._fetch_one(
            "SELECT * FROM halls WHERE hall_id = ?",
            (int(hall_id),),
        )

    def add(
        self,
        name: str,
        address: str,
        max_capacity: int,
        base_price: float,
        description: str = "",
        is_active: int = 1,
    ) -> int:
        """Добавляет новый банкетный зал в справочник.

        Args:
            name (str): Уникальное название зала (не короче 2 символов).
            address (str): Адрес расположения зала.
            max_capacity (int): Максимальная вместимость зала (строго больше 0).
            base_price (float): Базовая стоимость аренды зала в рублях (>= 0).
            description (str, optional): Текстовое описание зала. По умолчанию ``""``.
            is_active (int, optional): Признак активности (1 — активен, 0 — скрыт).
                По умолчанию 1.

        Returns:
            int: Присвоенный идентификатор нового зала (``hall_id``).

        Raises:
            ValueError: Если числовые аргументы не могут быть преобразованы.
            sqlite3.IntegrityError: При дублировании названия или нарушении CHECK.
        """
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO halls (name, address, max_capacity, base_price, description, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    name.strip(),
                    address.strip(),
                    int(max_capacity),
                    float(base_price),
                    description.strip() or None,
                    int(is_active),
                ),
            )
            return int(cur.lastrowid)

    def update(
        self,
        hall_id: int,
        name: str,
        address: str,
        max_capacity: int,
        base_price: float,
        description: str = "",
        is_active: int = 1,
    ) -> None:
        """Обновляет характеристики существующего банкетного зала.

        Args:
            hall_id (int): Идентификатор редактируемого зала.
            name (str): Обновлённое уникальное название зала.
            address (str): Обновлённый адрес.
            max_capacity (int): Новая максимальная вместимость (> 0).
            base_price (float): Новая базовая стоимость аренды (>= 0).
            description (str, optional): Новое описание зала. По умолчанию ``""``.
            is_active (int, optional): Признак активности (0 или 1). По умолчанию 1.

        Raises:
            ValueError: При некорректных числовых значениях.
            sqlite3.IntegrityError: При нарушении ограничений целостности БД.
        """
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE halls
                SET name = ?, address = ?, max_capacity = ?, base_price = ?, description = ?, is_active = ?
                WHERE hall_id = ?
                """,
                (
                    name.strip(),
                    address.strip(),
                    int(max_capacity),
                    float(base_price),
                    description.strip() or None,
                    int(is_active),
                    int(hall_id),
                ),
            )

    def delete(self, hall_id: int) -> None:
        """Удаляет банкетный зал по идентификатору.

        Связанные записи в таблице ``hall_layouts`` удаляются каскадно, если
        на них нет ссылок из заказов.

        Args:
            hall_id (int): Идентификатор удаляемого зала.

        Raises:
            sqlite3.IntegrityError: Если зал используется в существующих заказах
                таблицы ``event_orders`` (``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute("DELETE FROM halls WHERE hall_id = ?", (int(hall_id),))

    # ------------------------------------------------------------------
    # Справочник типовых схем рассадки и их привязка к залам
    # ------------------------------------------------------------------
    def get_seating_layouts(self) -> List[Dict[str, Any]]:
        """Получает справочник всех стандартных схем расстановки столов.

        Returns:
            List[Dict[str, Any]]: Список словарей с полями ``layout_id``,
            ``name`` и ``description``, упорядоченный по названию.
        """
        return self._fetch_all("SELECT * FROM seating_layouts ORDER BY name")

    def add_seating_layout(self, name: str, description: str = "") -> int:
        """Добавляет новый типовой вариант рассадки в справочник ``seating_layouts``.

        Args:
            name (str): Уникальное название схемы рассадки (не короче 2 символов).
            description (str, optional): Описание особенностей расстановки столов.
                По умолчанию ``""``.

        Returns:
            int: Присвоенный идентификатор новой схемы (``layout_id``).

        Raises:
            sqlite3.IntegrityError: При дублировании названия схемы.
        """
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO seating_layouts (name, description) VALUES (?, ?)",
                (name.strip(), description.strip() or None),
            )
            return int(cur.lastrowid)

    def get_hall_layouts(self, hall_id: Optional[int] = None) -> List[Dict[str, Any]]:
        """Получает список допустимых схем рассадки с ограничениями по гостям и столам.

        Args:
            hall_id (Optional[int], optional): Если указан, возвращаются только
                схемы рассадки для данного зала. Если ``None`` (по умолчанию),
                возвращаются все привязки по всем залам.

        Returns:
            List[Dict[str, Any]]: Список словарей с объединённой информацией из
            ``hall_layouts``, ``halls`` и ``seating_layouts`` (``hall_layout_id``,
            ``hall_id``, ``hall_name``, ``layout_id``, ``layout_name``,
            ``layout_description``, ``min_guests``, ``max_guests``, ``tables_count``).
        """
        sql = """
            SELECT hl.hall_layout_id, hl.hall_id, h.name AS hall_name,
                   hl.layout_id, sl.name AS layout_name, sl.description AS layout_description,
                   hl.min_guests, hl.max_guests, hl.tables_count
            FROM hall_layouts hl
            JOIN halls h ON h.hall_id = hl.hall_id
            JOIN seating_layouts sl ON sl.layout_id = hl.layout_id
        """
        params: Tuple[Any, ...] = ()
        if hall_id is not None:
            sql += " WHERE hl.hall_id = ?"
            params = (int(hall_id),)
        sql += " ORDER BY h.name, sl.name"
        return self._fetch_all(sql, params)

    def add_hall_layout(
        self,
        hall_id: int,
        layout_id: int,
        min_guests: int,
        max_guests: int,
        tables_count: int,
    ) -> int:
        """Привязывает схему рассадки к конкретному залу с заданием ограничений.

        На уровне СУБД триггер ``trg_hall_layout_capacity_ins`` проверяет, что
        ``max_guests`` не превышает максимальную вместимость зала.

        Args:
            hall_id (int): Идентификатор банкетного зала.
            layout_id (int): Идентификатор типовой схемы рассадки.
            min_guests (int): Минимальное допустимое количество гостей (> 0).
            max_guests (int): Максимальное допустимое количество гостей
                (``>= min_guests`` и ``<= halls.max_capacity``).
            tables_count (int): Количество столов в данной рассадке (> 0).

        Returns:
            int: Присвоенный идентификатор записи (``hall_layout_id``).

        Raises:
            ValueError: При некорректных целочисленных параметрах.
            sqlite3.IntegrityError: Если пара ``(hall_id, layout_id)`` уже
                существует или нарушены ограничения вместимости/диапазона.
        """
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO hall_layouts (hall_id, layout_id, min_guests, max_guests, tables_count)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    int(hall_id),
                    int(layout_id),
                    int(min_guests),
                    int(max_guests),
                    int(tables_count),
                ),
            )
            return int(cur.lastrowid)

    def update_hall_layout(
        self,
        hall_layout_id: int,
        min_guests: int,
        max_guests: int,
        tables_count: int,
    ) -> None:
        """Изменяет ограничения по числу гостей и столов для привязанной рассадки.

        Args:
            hall_layout_id (int): Идентификатор записи в таблице ``hall_layouts``.
            min_guests (int): Новое минимальное количество гостей (> 0).
            max_guests (int): Новое максимальное количество гостей
                (не должно превышать вместимость зала).
            tables_count (int): Новое количество столов (> 0).

        Raises:
            ValueError: При некорректных целочисленных значениях.
            sqlite3.IntegrityError: При срабатывании триггера вместимости или CHECK.
        """
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE hall_layouts
                SET min_guests = ?, max_guests = ?, tables_count = ?
                WHERE hall_layout_id = ?
                """,
                (int(min_guests), int(max_guests), int(tables_count), int(hall_layout_id)),
            )

    def delete_hall_layout(self, hall_layout_id: int) -> None:
        """Удаляет привязку схемы рассадки к залу.

        Args:
            hall_layout_id (int): Идентификатор удаляемой записи ``hall_layouts``.

        Raises:
            sqlite3.IntegrityError: Если данный вариант рассадки используется
                в существующих заказах (``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM hall_layouts WHERE hall_layout_id = ?",
                (int(hall_layout_id),),
            )

    # ------------------------------------------------------------------
    # Подбор свободных залов и допустимых рассадок на слот
    # ------------------------------------------------------------------
    def get_available(
        self,
        event_date: str,
        start_time: str,
        end_time: str,
        guests_count: int,
        exclude_order_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Подбирает активные залы, свободные на указанный интервал и вмещающие гостей.

        Проверяет четыре условия: зал активен, его вместимость достаточна для
        заявленного числа гостей, у зала существует хотя бы одна подходящая по
        диапазону схема рассадки, и отсутствуют пересекающиеся неотменённые заказы.

        Args:
            event_date (str): Дата мероприятия в формате ``YYYY-MM-DD``.
            start_time (str): Время начала в формате ``HH:MM``.
            end_time (str): Время окончания в формате ``HH:MM``.
            guests_count (int): Планируемое количество гостей.
            exclude_order_id (Optional[int], optional): Идентификатор заказа,
                который следует исключить из проверки пересечений (используется
                при редактировании существующего заказа). По умолчанию ``None``.

        Returns:
            List[Dict[str, Any]]: Список словарей с данными подходящих свободных
            залов, отсортированный по базовой цене аренды и вместимости по возрастанию.
        """
        return self._fetch_all(
            """
            SELECT h.*
            FROM halls h
            WHERE h.is_active = 1
              AND h.max_capacity >= ?
              AND EXISTS (
                  SELECT 1 FROM hall_layouts hl
                  WHERE hl.hall_id = h.hall_id
                    AND ? BETWEEN hl.min_guests AND hl.max_guests
              )
              AND NOT EXISTS (
                  SELECT 1 FROM event_orders eo
                  WHERE eo.hall_id = h.hall_id
                    AND eo.event_date = ?
                    AND eo.status != 'Отменён'
                    AND (? IS NULL OR eo.order_id != ?)
                    AND ? < eo.end_time
                    AND ? > eo.start_time
              )
            ORDER BY h.base_price ASC, h.max_capacity ASC
            """,
            (
                int(guests_count),
                int(guests_count),
                event_date,
                exclude_order_id,
                exclude_order_id,
                start_time,
                end_time,
            ),
        )

    def get_matching_layouts(self, hall_id: int, guests_count: int) -> List[Dict[str, Any]]:
        """Получает схемы рассадки выбранного зала, подходящие под число гостей.

        Args:
            hall_id (int): Идентификатор выбранного банкетного зала.
            guests_count (int): Количество приглашённых гостей.

        Returns:
            List[Dict[str, Any]]: Список словарей с допустимыми вариантами
            рассадки (``min_guests <= guests_count <= max_guests``),
            отсортированный по названию схемы.
        """
        return self._fetch_all(
            """
            SELECT hl.hall_layout_id, hl.hall_id, hl.layout_id,
                   sl.name AS layout_name, sl.description AS layout_description,
                   hl.min_guests, hl.max_guests, hl.tables_count
            FROM hall_layouts hl
            JOIN seating_layouts sl ON sl.layout_id = hl.layout_id
            WHERE hl.hall_id = ?
              AND ? BETWEEN hl.min_guests AND hl.max_guests
            ORDER BY sl.name
            """,
            (int(hall_id), int(guests_count)),
        )
