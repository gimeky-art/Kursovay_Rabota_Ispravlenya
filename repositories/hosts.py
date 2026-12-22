"""
Репозиторий для работы с ведущими мероприятий (таблица hosts) в ИС «EventPlanner».
"""

from typing import Any, Dict, List, Optional

from repositories.base import BaseRepository


class HostRepository(BaseRepository):
    """Репозиторий управления справочником ведущих и проверки их занятости."""

    def get_all(self, active_only: bool = False) -> List[Dict[str, Any]]:
        """Получает список ведущих из базы данных, упорядоченный по полному имени.

        Метод выполняет SQL-запрос к таблице ``hosts`` и возвращает все её записи
        в виде списка словарей. При необходимости можно отфильтровать только
        активных ведущих.

        Args:
            active_only (bool, optional): Если ``True``, возвращаются только
                ведущие с признаком активности (``is_active = 1``). Если ``False``
                (по умолчанию), возвращаются все ведущие независимо от статуса.

        Returns:
            List[Dict[str, Any]]: Список словарей, где каждый словарь представляет
            одну запись из таблицы ``hosts`` (``host_id``, ``full_name``, ``phone``,
            ``experience_years``, ``fee``, ``specialization``, ``is_active``).
            Результат отсортирован по полю ``full_name`` по возрастанию.
        """
        where = "WHERE is_active = 1" if active_only else ""
        return self._fetch_all(f"SELECT * FROM hosts {where} ORDER BY full_name")

    def get_by_id(self, host_id: int) -> Optional[Dict[str, Any]]:
        """Получает карточку одного ведущего по его идентификатору.

        Args:
            host_id (int): Уникальный идентификатор ведущего (``host_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь с данными ведущего или ``None``,
            если запись не найдена.
        """
        return self._fetch_one(
            "SELECT * FROM hosts WHERE host_id = ?",
            (int(host_id),),
        )

    def add(
        self,
        full_name: str,
        phone: str,
        experience_years: int,
        fee: float,
        specialization: str = "",
        is_active: int = 1,
    ) -> int:
        """Добавляет нового ведущего в базу данных.

        Args:
            full_name (str): ФИО ведущего (не короче 2 символов).
            phone (str): Уникальный контактный телефон (не короче 7 символов).
            experience_years (int): Стаж работы ведущим в полных годах (>= 0).
            fee (float): Стоимость услуг (гонорар) за мероприятие в рублях (>= 0).
            specialization (str, optional): Специализация и формат программ.
                По умолчанию ``""``.
            is_active (int, optional): Признак доступности к назначению (0 или 1).
                По умолчанию 1.

        Returns:
            int: Присвоенный первичный ключ (``host_id``) новой записи.

        Raises:
            ValueError: Если числовые аргументы некорректны.
            sqlite3.IntegrityError: При дублировании телефона или нарушении CHECK.
        """
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO hosts (full_name, phone, experience_years, fee, specialization, is_active)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    full_name.strip(),
                    phone.strip(),
                    int(experience_years),
                    float(fee),
                    specialization.strip() or None,
                    int(is_active),
                ),
            )
            return int(cur.lastrowid)

    def update(
        self,
        host_id: int,
        full_name: str,
        phone: str,
        experience_years: int,
        fee: float,
        specialization: str = "",
        is_active: int = 1,
    ) -> None:
        """Обновляет анкетные данные и ставку существующего ведущего.

        Args:
            host_id (int): Идентификатор редактируемого ведущего.
            full_name (str): Новое ФИО ведущего.
            phone (str): Новый уникальный контактный телефон.
            experience_years (int): Обновлённый стаж работы в годах (>= 0).
            fee (float): Обновлённый гонорар в рублях (>= 0).
            specialization (str, optional): Обновлённая специализация. По умолчанию ``""``.
            is_active (int, optional): Признак доступности к заказам (0 или 1).
                По умолчанию 1.

        Raises:
            ValueError: При некорректных числовых значениях.
            sqlite3.IntegrityError: При конфликте уникальности телефона или CHECK.
        """
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE hosts
                SET full_name = ?, phone = ?, experience_years = ?, fee = ?, specialization = ?, is_active = ?
                WHERE host_id = ?
                """,
                (
                    full_name.strip(),
                    phone.strip(),
                    int(experience_years),
                    float(fee),
                    specialization.strip() or None,
                    int(is_active),
                    int(host_id),
                ),
            )

    def delete(self, host_id: int) -> None:
        """Удаляет запись ведущего из базы данных.

        Args:
            host_id (int): Идентификатор удаляемого ведущего.

        Raises:
            sqlite3.IntegrityError: Если ведущий назначен хотя бы на один заказ
                в таблице ``event_orders`` (``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute("DELETE FROM hosts WHERE host_id = ?", (int(host_id),))

    def get_available(
        self,
        event_date: str,
        start_time: str,
        end_time: str,
        exclude_order_id: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Подбирает активных ведущих, свободных в заданную дату и время.

        Исключает специалистов, у которых есть неотменённый заказ на указанную
        дату с пересекающимся временным интервалом.

        Args:
            event_date (str): Дата мероприятия в формате ``YYYY-MM-DD``.
            start_time (str): Время начала в формате ``HH:MM``.
            end_time (str): Время окончания в формате ``HH:MM``.
            exclude_order_id (Optional[int], optional): Идентификатор заказа,
                исключаемого из проверки при редактировании. По умолчанию ``None``.

        Returns:
            List[Dict[str, Any]]: Список словарей со свободными ведущими,
            отсортированный по размеру гонорара и ФИО по возрастанию.
        """
        return self._fetch_all(
            """
            SELECT ho.*
            FROM hosts ho
            WHERE ho.is_active = 1
              AND NOT EXISTS (
                  SELECT 1 FROM event_orders eo
                  WHERE eo.host_id = ho.host_id
                    AND eo.event_date = ?
                    AND eo.status != 'Отменён'
                    AND (? IS NULL OR eo.order_id != ?)
                    AND ? < eo.end_time
                    AND ? > eo.start_time
              )
            ORDER BY ho.fee ASC, ho.full_name ASC
            """,
            (event_date, exclude_order_id, exclude_order_id, start_time, end_time),
        )
