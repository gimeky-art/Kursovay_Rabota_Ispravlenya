"""
Модульные тесты для подсистемы отчётов (``reports.py``) и диаграмм (``charts.py``).
"""

import os
from datetime import date, timedelta

import matplotlib
matplotlib.use("Agg")

from charts import CHART_TYPES, build_chart
from reports import (
    REPORT_CATALOG,
    export_table_to_csv,
    generate_order_sheet_html,
    run_report,
)
from tests.base_test import BaseEventPlannerTestCase


class TestReportsAndCharts(BaseEventPlannerTestCase):
    """Тесты 8 SQL-отчётов, экспорта CSV/HTML и 4 аналитических диаграмм."""

    def test_all_eight_reports_execute_successfully(self) -> None:
        """Проверяет успешное выполнение всех 8 отчётов из каталога ``REPORT_CATALOG``."""
        self.assertEqual(len(REPORT_CATALOG), 8)
        sample_params = {
            "status": "Все",
            "date": (date.today() + timedelta(days=7)).strftime("%Y-%m-%d"),
            "start_time": "18:00",
            "end_time": "23:00",
            "guests": 50,
            "date_from": (date.today() - timedelta(days=90)).strftime("%Y-%m-%d"),
            "date_to": (date.today() + timedelta(days=120)).strftime("%Y-%m-%d"),
            "keyword": "Джаз",
        }
        for report in REPORT_CATALOG:
            headers, rows, sql = run_report(self.db, report["key"], sample_params)
            self.assertGreater(len(headers), 0, f"Пустые заголовки в отчёте {report['key']}")
            self.assertIn("SELECT", sql.upper())
            for row in rows:
                self.assertEqual(len(row), len(headers))

    def test_unknown_report_key_raises_value_error(self) -> None:
        """Проверяет генерацию ``ValueError`` при передаче несуществующего кода отчёта."""
        with self.assertRaises(ValueError):
            run_report(self.db, "non_existent_report", {})

    def test_export_table_to_csv_with_utf8_bom(self) -> None:
        """Проверяет экспорт отчёта в CSV с маркером BOM для корректного открытия в Excel."""
        headers, rows, _ = run_report(self.db, "top_appetizers", {})
        out_csv = os.path.join(self.temp_dir.name, "report.csv")
        export_table_to_csv(out_csv, headers, rows)

        self.assertTrue(os.path.exists(out_csv))
        with open(out_csv, "rb") as f:
            raw = f.read()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        decoded = raw.decode("utf-8-sig")
        self.assertIn("Закуска;Категория", decoded)

    def test_generate_order_sheet_html_escapes_special_chars(self) -> None:
        """Проверяет генерацию HTML-бланка и экранирование потенциально опасных символов."""
        details = self.db.orders.get_full_details(5)
        self.assertIsNotNone(details)
        details["event_title"] = '<script>alert("xss")</script> Банкет'
        html_doc = generate_order_sheet_html(details)

        self.assertIn("Лист конфигурации заказа №5", html_doc)
        self.assertNotIn("<script>alert", html_doc)
        self.assertIn("&lt;script&gt;", html_doc)

    def test_all_four_charts_build_with_data_and_when_empty(self) -> None:
        """Проверяет построение всех 4 диаграмм с данными и при отмене всех заказов."""
        self.assertEqual(len(CHART_TYPES), 4)
        for chart_key, _ in CHART_TYPES:
            fig = build_chart(self.db, chart_key)
            png_path = os.path.join(self.temp_dir.name, f"{chart_key}.png")
            fig.savefig(png_path, dpi=100)
            self.assertGreater(os.path.getsize(png_path), 4000)

        # Проверка неизвестного типа диаграммы
        with self.assertRaises(ValueError):
            build_chart(self.db, "unknown_chart")

        # Проверка крайнего случая: все заказы отменены (не должно быть ошибок деления/пустых списков)
        for order in self.db.orders.get_all():
            self.db.orders.update_status(order["order_id"], "Отменён")
        for chart_key, _ in CHART_TYPES:
            fig = build_chart(self.db, chart_key)
            self.assertIsNotNone(fig)
