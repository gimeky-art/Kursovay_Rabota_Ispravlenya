========================================================================
Информационная система «EventPlanner — Заказ праздничного вечера»
Курсовой проект по дисциплине «Базы данных» (Тема 6)
========================================================================

1. БЫСТРЫЙ ЗАПУСК (WINDOWS)
---------------------------
- Первый запуск: двойной клик по install_and_run.bat.
- Повторные запуски: двойной клик по EventPlanner.pyw (без консоли).
- Сборка автономного EXE: двойной клик по build_exe.bat.
- Запуск unit-тестов: двойной клик по run_tests.bat
  или команда: python -m unittest discover -s tests -v

2. АРХИТЕКТУРА ПРОЕКТА
----------------------
- database.py         — DatabaseConnection и фасад EventPlannerDB (Facade + DI)
- repositories/       — пакет репозиториев (Repository Pattern):
    base.py           — BaseRepository
    clients.py        — ClientRepository (заказчики)
    halls.py          — HallRepository (залы и схемы рассадки)
    hosts.py          — HostRepository (ведущие)
    appetizers.py     — AppetizerRepository (стартовые закуски)
    genres.py         — MusicGenreRepository (музыкальные жанры)
    orders.py         — OrderRepository (заказы и транзакции)
- tests/              — модульные (unit) тесты (unittest)
- main.py, ui_*.py    — графический интерфейс (Tkinter / ttk)
- reports.py          — 8 SQL-отчётов, экспорт CSV и HTML-бланк
- charts.py           — 4 аналитические диаграммы (matplotlib)
- schema.sql          — DDL-скрипт БД (11 таблиц НФБК, 6 индексов, VIEW, 9 триггеров)
- seed_data.sql       — начальное заполнение демонстрационной БД
