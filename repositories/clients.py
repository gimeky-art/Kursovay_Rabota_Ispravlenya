"""
Репозиторий для работы с заказчиками (таблица clients) в ИС «EventPlanner».
"""

from typing import Any, Dict, List, Optional

from repositories.base import BaseRepository


class ClientRepository(BaseRepository):
    """Репозиторий управления записями заказчиков (частных и корпоративных клиентов).

    Инкапсулирует все SQL-операции чтения, поиска, добавления, обновления
    и удаления для таблицы ``clients``.
    """

    def get_all(self, search: str = "") -> List[Dict[str, Any]]:
        """Получает список заказчиков из базы данных, упорядоченный по ФИО.

        При передаче непустой строки поиска выполняется фильтрация по частичному
        совпадению ФИО, контактного телефона или наименования организации.

        Args:
            search (str, optional): Строка поиска по ФИО, телефону или
                организации. Если пустая (по умолчанию), возвращаются все клиенты.

        Returns:
            List[Dict[str, Any]]: Список словарей с полями таблицы ``clients``
            (``client_id``, ``full_name``, ``phone``, ``email``, ``organization``),
            отсортированный по полю ``full_name`` по возрастанию.
        """
        if search.strip():
            like = f"%{search.strip()}%"
            return self._fetch_all(
                """
                SELECT * FROM clients
                WHERE full_name LIKE ? OR phone LIKE ? OR COALESCE(organization, '') LIKE ?
                ORDER BY full_name
                """,
                (like, like, like),
            )
        return self._fetch_all("SELECT * FROM clients ORDER BY full_name")

    def get_by_id(self, client_id: int) -> Optional[Dict[str, Any]]:
        """Получает карточку одного заказчика по его идентификатору.

        Args:
            client_id (int): Уникальный идентификатор заказчика (``client_id``).

        Returns:
            Optional[Dict[str, Any]]: Словарь с данными заказчика или ``None``,
            если запись с таким идентификатором не существует.
        """
        return self._fetch_one(
            "SELECT * FROM clients WHERE client_id = ?",
            (int(client_id),),
        )

    def add(
        self,
        full_name: str,
        phone: str,
        email: str = "",
        organization: str = "",
    ) -> int:
        """Добавляет нового заказчика в таблицу ``clients``.

        Args:
            full_name (str): Полное имя заказчика (не короче 2 символов).
            phone (str): Уникальный контактный телефон (не короче 7 символов).
            email (str, optional): Адрес электронной почты. По умолчанию пустая строка.
            organization (str, optional): Название компании для корпоративного
                заказчика. По умолчанию пустая строка (сохраняется как NULL).

        Returns:
            int: Присвоенный первичный ключ (``client_id``) новой записи.

        Raises:
            sqlite3.IntegrityError: При нарушении уникальности телефона или
                ограничений CHECK (слишком короткое ФИО или телефон).
        """
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO clients (full_name, phone, email, organization) VALUES (?, ?, ?, ?)",
                (
                    full_name.strip(),
                    phone.strip(),
                    email.strip() or None,
                    organization.strip() or None,
                ),
            )
            return int(cur.lastrowid)

    def update(
        self,
        client_id: int,
        full_name: str,
        phone: str,
        email: str = "",
        organization: str = "",
    ) -> None:
        """Обновляет контактные данные существующего заказчика.

        Args:
            client_id (int): Идентификатор обновляемого заказчика.
            full_name (str): Новое ФИО заказчика (не короче 2 символов).
            phone (str): Новый уникальный телефон (не короче 7 символов).
            email (str, optional): Новый адрес электронной почты. По умолчанию ``""``.
            organization (str, optional): Новое название организации. По умолчанию ``""``.

        Raises:
            sqlite3.IntegrityError: При конфликте уникальности телефона или
                нарушении ограничений CHECK.
        """
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE clients
                SET full_name = ?, phone = ?, email = ?, organization = ?
                WHERE client_id = ?
                """,
                (
                    full_name.strip(),
                    phone.strip(),
                    email.strip() or None,
                    organization.strip() or None,
                    int(client_id),
                ),
            )

    def delete(self, client_id: int) -> None:
        """Удаляет заказчика из базы данных по идентификатору.

        Args:
            client_id (int): Идентификатор удаляемого заказчика.

        Raises:
            sqlite3.IntegrityError: Если у заказчика имеются связанные заказы
                в таблице ``event_orders`` (ограничение ``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute("DELETE FROM clients WHERE client_id = ?", (int(client_id),))
