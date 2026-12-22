"""
Репозиторий для работы со справочником музыкальных жанров (таблица music_genres).
"""

from typing import Any, Dict, List

from repositories.base import BaseRepository


class MusicGenreRepository(BaseRepository):
    """Репозиторий управления справочником музыкальных жанров."""

    def get_all(self) -> List[Dict[str, Any]]:
        """Получает полный список музыкальных жанров, упорядоченный по алфавиту.

        Returns:
            List[Dict[str, Any]]: Список словарей с полями ``genre_id`` и ``name``,
            отсортированный по полю ``name`` по возрастанию.
        """
        return self._fetch_all("SELECT * FROM music_genres ORDER BY name")

    def add(self, name: str) -> int:
        """Добавляет новый музыкальный жанр в справочник.

        Args:
            name (str): Уникальное название музыкального жанра (не короче 2 символов).

        Returns:
            int: Присвоенный идентификатор нового жанра (``genre_id``).

        Raises:
            sqlite3.IntegrityError: При дублировании названия или нарушении CHECK.
        """
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO music_genres (name) VALUES (?)",
                (name.strip(),),
            )
            return int(cur.lastrowid)

    def delete(self, genre_id: int) -> None:
        """Удаляет музыкальный жанр из справочника по идентификатору.

        Args:
            genre_id (int): Идентификатор удаляемого жанра.

        Raises:
            sqlite3.IntegrityError: Если жанр выбран хотя бы в одном заказе
                таблицы ``order_music_genres`` (``ON DELETE RESTRICT``).
        """
        with self._connect() as conn:
            conn.execute(
                "DELETE FROM music_genres WHERE genre_id = ?",
                (int(genre_id),),
            )
