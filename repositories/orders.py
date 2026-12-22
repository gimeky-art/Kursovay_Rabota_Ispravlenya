"""
Репозиторий для работы с заказами праздничных вечеров в ИС «EventPlanner».

Обеспечивает транзакционное управление агрегатом «Заказ» (таблицы
``event_orders``, ``order_appetizers``, ``order_music_preferences``,
``order_music_genres`` и представление ``v_order_summary``).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from repositories.base import BaseRepository


class OrderRepository(BaseRepository):
    """Репозиторий управления заказами мероприятий и их полной конфигурацией."""

    def get_all(
        self,
        status_filter: str = "Все",
        search: str = "",
    ) -> List[Dict[str, Any]]:
        """Получает реестр заказов с итоговыми суммами из представления ``v_order_summary``.

        Поддерживает фильтрацию по статусу мероприятия и полнотекстовый поиск
        по названию события, ФИО заказчика, названию зала и ФИО ведущего.

        Args:
            status_filter (str, optional): Фильтр по статусу (``"Подтверждён"``,
                ``"Завершён"``, ``"Отменён"`` или ``"Все"``). По умолчанию ``"Все"``.
            search (str, optional): Строка поиска по основным реквизитам заказа.
                По умолчанию пустая строка.

        Returns:
            List[Dict[str, Any]]: Список словарей с расчётными сводными данными
            заказов, отсортированный по дате и времени проведения по убыванию.
        """
        clauses: List[str] = []
        params: List[Any] = []
        if status_filter and status_filter != "Все":
            clauses.append("status = ?")
            params.append(status_filter)
        if search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(event_title LIKE ? OR client_name LIKE ? OR hall_name LIKE ? OR host_name LIKE ?)"
            )
            params.extend([like, like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._fetch_all(
            f"SELECT * FROM v_order_summary {where} ORDER BY event_date DESC, start_time DESC",
            tuple(params),
        )

    def get_status_info(self, order_id: int) -> Optional[Dict[str, Any]]:
        """Получает текущий статус и название заказа по его идентификатору.

        Args:
            order_id (int): Номер заказа (``order_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь с ключами ``status`` и
            ``event_title``, либо ``None``, если заказ не найден.
        """
        return self._fetch_one(
            "SELECT status, event_title FROM event_orders WHERE order_id = ?",
            (int(order_id),),
        )

    def get_full_details(self, order_id: int) -> Optional[Dict[str, Any]]:
        """Возвращает полную конфигурацию заказа со всеми связанными сущностями.

        Объединяет сводную информацию из ``v_order_summary``, примечания и код
        рассадки из ``event_orders``, набор стартовых закусок с подытогами,
        музыкальные пожелания (исполнители, стоп-лист, заметки DJ) и список жанров.

        Args:
            order_id (int): Номер запрашиваемого заказа (``order_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь полной конфигурации заказа
            (дополнительно содержит ключи ``hall_layout_id``, ``notes``,
            ``appetizers``, ``music``, ``genres``), либо ``None``, если заказ
            с таким номером отсутствует в базе данных.
        """
        summary = self._fetch_one(
            "SELECT * FROM v_order_summary WHERE order_id = ?",
            (int(order_id),),
        )
        if not summary:
            return None

        raw = self._fetch_one(
            "SELECT hall_layout_id, notes FROM event_orders WHERE order_id = ?",
            (int(order_id),),
        )
        summary["hall_layout_id"] = raw["hall_layout_id"]
        summary["notes"] = raw["notes"] or ""
        summary["appetizers"] = self._fetch_all(
            """
            SELECT oa.appetizer_id, a.name, a.category, a.weight_grams,
                   oa.quantity, oa.unit_price,
                   ROUND(oa.quantity * oa.unit_price, 2) AS subtotal
            FROM order_appetizers oa
            JOIN appetizers a ON a.appetizer_id = oa.appetizer_id
            WHERE oa.order_id = ?
            ORDER BY a.category, a.name
            """,
            (int(order_id),),
        )
        music = self._fetch_one(
            "SELECT preferred_artists, unwanted_music, dj_notes FROM order_music_preferences WHERE order_id = ?",
            (int(order_id),),
        )
        summary["music"] = music or {
            "preferred_artists": "",
            "unwanted_music": "",
            "dj_notes": "",
        }
        summary["genres"] = self._fetch_all(
            """
            SELECT mg.genre_id, mg.name
            FROM order_music_genres omg
            JOIN music_genres mg ON mg.genre_id = omg.genre_id
            WHERE omg.order_id = ?
            ORDER BY mg.name
            """,
            (int(order_id),),
        )
        return summary

    def save(
        self,
        *,
        client_id: int,
        hall_id: int,
        hall_layout_id: int,
        host_id: int,
        event_title: str,
        event_date: str,
        start_time: str,
        end_time: str,
        guests_count: int,
        status: str,
        notes: str,
        appetizers: List[Tuple[int, int, float]],
        genre_ids: List[int],
        preferred_artists: str,
        unwanted_music: str,
        dj_notes: str,
        order_id: Optional[int] = None,
    ) -> int:
        """Транзакционно создаёт новый или обновляет существующий заказ вечера.

        Перед обращением к БД проверяет формат даты, времени и корректность
        временного интервала. В рамках одной ACID-транзакции сохраняет шапку
        заказа, табличную часть стартовых закусок, музыкальные предпочтения
        и выбранные музыкальные жанры. При срабатывании любого серверного
        триггера изменения полностью откатываются.

        Args:
            client_id (int): Идентификатор заказчика.
            hall_id (int): Идентификатор банкетного зала.
            hall_layout_id (int): Идентификатор варианта рассадки в этом зале.
            host_id (int): Идентификатор ведущего мероприятия.
            event_title (str): Название праздничного вечера (не короче 2 символов).
            event_date (str): Дата проведения в формате ``YYYY-MM-DD``.
            start_time (str): Время начала в формате ``HH:MM``.
            end_time (str): Время окончания в формате ``HH:MM`` (строго позже ``start_time``).
            guests_count (int): Количество гостей (> 0, в пределах зала и рассадки).
            status (str): Статус заказа (``"Подтверждён"``, ``"Завершён"`` или ``"Отменён"``).
            notes (str): Общие примечания к мероприятию.
            appetizers (List[Tuple[int, int, float]]): Список кортежей
                ``(appetizer_id, quantity, unit_price)`` для стартовых закусок.
            genre_ids (List[int]): Список идентификаторов выбранных музыкальных жанров.
            preferred_artists (str): Желаемые исполнители и композиции.
            unwanted_music (str): Стоп-лист нежелательной музыки.
            dj_notes (str): Дополнительные комментарии для диджея.
            order_id (Optional[int], optional): Если ``None`` (по умолчанию),
                создаётся новый заказ; если передан номер, обновляется существующий.

        Returns:
            int: Идентификатор созданного или обновлённого заказа (``order_id``).

        Raises:
            ValueError: При неверном формате даты/времени или если время окончания
                не позже времени начала.
            sqlite3.IntegrityError: При нарушении бизнес-правил или триггеров БД
                (прошедшая дата, превышение вместимости, неверная рассадка,
                пересечение брони зала или ведущего, архивная закуска).
        """
        try:
            datetime.strptime(event_date, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError(
                "Неверный формат даты. Используйте ГГГГ-ММ-ДД (например, 2026-12-25)."
            ) from exc

        for label, tval in (("времени начала", start_time), ("времени окончания", end_time)):
            try:
                datetime.strptime(tval, "%H:%M")
            except ValueError as exc:
                raise ValueError(
                    f"Неверный формат {label}. Используйте ЧЧ:ММ (например, 18:00)."
                ) from exc

        if end_time <= start_time:
            raise ValueError("Время окончания мероприятия должно быть позже времени начала.")

        with self._connect() as conn:
            if order_id is None:
                cur = conn.execute(
                    """
                    INSERT INTO event_orders (
                        client_id, hall_id, hall_layout_id, host_id,
                        event_title, event_date, start_time, end_time,
                        guests_count, status, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        int(client_id),
                        int(hall_id),
                        int(hall_layout_id),
                        int(host_id),
                        event_title.strip(),
                        event_date,
                        start_time,
                        end_time,
                        int(guests_count),
                        status,
                        notes.strip() or None,
                    ),
                )
                target_id = int(cur.lastrowid)
            else:
                conn.execute(
                    """
                    UPDATE event_orders
                    SET client_id = ?, hall_id = ?, hall_layout_id = ?, host_id = ?,
                        event_title = ?, event_date = ?, start_time = ?, end_time = ?,
                        guests_count = ?, status = ?, notes = ?
                    WHERE order_id = ?
                    """,
                    (
                        int(client_id),
                        int(hall_id),
                        int(hall_layout_id),
                        int(host_id),
                        event_title.strip(),
                        event_date,
                        start_time,
                        end_time,
                        int(guests_count),
                        status,
                        notes.strip() or None,
                        int(order_id),
                    ),
                )
                target_id = int(order_id)
                conn.execute("DELETE FROM order_appetizers WHERE order_id = ?", (target_id,))
                conn.execute("DELETE FROM order_music_genres WHERE order_id = ?", (target_id,))
                conn.execute("DELETE FROM order_music_preferences WHERE order_id = ?", (target_id,))

            for app_id, qty, unit_price in appetizers:
                conn.execute(
                    """
                    INSERT INTO order_appetizers (order_id, appetizer_id, quantity, unit_price)
                    VALUES (?, ?, ?, ?)
                    """,
                    (target_id, int(app_id), int(qty), float(unit_price)),
                )

            conn.execute(
                """
                INSERT INTO order_music_preferences (order_id, preferred_artists, unwanted_music, dj_notes)
                VALUES (?, ?, ?, ?)
                """,
                (
                    target_id,
                    preferred_artists.strip() or None,
                    unwanted_music.strip() or None,
                    dj_notes.strip() or None,
                ),
            )

            for gid in sorted(set(genre_ids)):
                conn.execute(
                    "INSERT INTO order_music_genres (order_id, genre_id) VALUES (?, ?)",
                    (target_id, int(gid)),
                )

            return target_id

    def update_status(self, order_id: int, new_status: str) -> None:
        """Изменяет статус существующего заказа.

        При переводе в статус ``"Отменён"`` зал и ведущий автоматически
        освобождаются. При возврате в ``"Подтверждён"`` или ``"Завершён"``
        триггеры БД проверяют актуальность даты и отсутствие конфликтов слотов.

        Args:
            order_id (int): Номер заказа.
            new_status (str): Новый статус (``"Подтверждён"``, ``"Завершён"``
                или ``"Отменён"``).

        Raises:
            sqlite3.IntegrityError: Если новый статус нарушает ограничение CHECK
                или серверные триггеры (прошедшая дата, занятый зал/ведущий).
        """
        with self._connect() as conn:
            conn.execute(
                "UPDATE event_orders SET status = ? WHERE order_id = ?",
                (new_status, int(order_id)),
            )

    def delete(self, order_id: int) -> None:
        """Безвозвратно удаляет заказ и каскадно связанные с ним детали.

        Связанные строки в ``order_appetizers``, ``order_music_preferences``
        и ``order_music_genres`` удаляются автоматически (``ON DELETE CASCADE``).

        Args:
            order_id (int): Номер удаляемого заказа.
        """
        with self._connect() as conn:
            conn.execute("DELETE FROM event_orders WHERE order_id = ?", (int(order_id),))
