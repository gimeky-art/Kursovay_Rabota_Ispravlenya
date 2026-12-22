"""
Пакет репозиториев слоя доступа к данным (DAL) ИС «EventPlanner».

Реализует паттерн «Репозиторий» (Repository), разделяя ответственность
за работу с сущностями базы данных на независимые специализированные классы.
"""

from repositories.appetizers import AppetizerRepository
from repositories.base import BaseRepository
from repositories.clients import ClientRepository
from repositories.genres import MusicGenreRepository
from repositories.halls import HallRepository
from repositories.hosts import HostRepository
from repositories.orders import OrderRepository

__all__ = [
    "BaseRepository",
    "ClientRepository",
    "HallRepository",
    "HostRepository",
    "AppetizerRepository",
    "MusicGenreRepository",
    "OrderRepository",
]
