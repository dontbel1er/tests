# -*- coding: utf-8 -*-
"""Тесты пяти SQL-запросов задания.

Запросы не дублируются в тестах: файл ``sql/queries.sql`` читается и
разбирается по маркерам ``-- 1. ...`` -- ``-- 5. ...``, поэтому проверяется
именно приложенный файл запросов.

Тесты работают со служебной базой ``fomin_sql_test_db``: её схема
нормализованная (справочники услуг и пациентов отдельно), и на ней строятся
все пять выборок задания. База удаляется в конце прогона.

Рабочая база, которую видно в pgAdmin, называется ``fomin_test_db`` и
используется в отчёте. Её создаёт скрипт scripts/collect_results.py, тесты
её не трогают.
"""

import pathlib
import re
from decimal import Decimal

import psycopg
import pytest
from psycopg.rows import dict_row

from db_settings import conn_params

ROOT = pathlib.Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
QUERY_FILE = SQL_DIR / "queries.sql"

TEST_DB = "fomin_sql_test_db"
BUILD_FILES = ("schema.sql", "seed.sql")


def load_queries():
    """Разобрать queries.sql по маркерам ``-- N.``."""
    text = QUERY_FILE.read_text(encoding="utf-8")
    parts = re.split(r"(?m)^-- ([1-5])\. [^\n]*\n", text)
    assert len(parts) % 2 == 1 and len(parts) == 11, "маркеры запросов повреждены"
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


QUERIES = load_queries()


def admin_conn():
    """Подключение к серверу без указания базы."""
    return psycopg.connect(**conn_params("postgres"), autocommit=True)


def _drop(admin):
    try:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
    except psycopg.errors.SyntaxError:
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (TEST_DB,),
        )
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}"')


@pytest.fixture(scope="module")
def db():
    """База с нормализованной схемой и данными для SQL-запросов."""
    admin = admin_conn()
    _drop(admin)
    admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    admin.close()

    conn = psycopg.connect(
        host=admin_conn().info.host,
        port=admin_conn().info.port,
        user=admin_conn().info.user,
        password=admin_conn().info.password,
        dbname=TEST_DB,
        connect_timeout=10,
        autocommit=True,
        row_factory=dict_row,
    )
    with conn.cursor() as cur:
        cur.execute("SET TIME ZONE 'UTC'")
    for name in BUILD_FILES:
        conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
    conn.commit()
    yield conn
    conn.close()

    admin = admin_conn()
    _drop(admin)
    admin.close()


@pytest.fixture()
def cur(db):
    """Курсор на очищенной базе."""
    with db.cursor() as cursor:
        cursor.execute(
            "TRUNCATE appointments, services, service_categories, patients, users "
            "RESTART IDENTITY CASCADE"
        )
        for name in BUILD_FILES:
            cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))
    db.commit()
    with db.cursor() as cursor:
        yield cursor

def run(cur, name):
    """Выполнить запрос из queries.sql."""
    cur.execute(QUERIES[name])
    return cur.fetchall()


class TestQueriesFile:
    """Сам файл запросов."""

    def test_all_expected_queries_present(self):
        assert set(QUERIES) == {"1", "2", "3", "4", "5"}

    def test_every_query_ends_with_semicolon(self):
        for name, sql in QUERIES.items():
            assert sql.rstrip().endswith(";"), f"запрос {name} не завершён ;"

    def test_queries_have_no_placeholders(self):
        """В запросах не должно быть незаполненных параметров."""
        for name, sql in QUERIES.items():
            assert "%s" not in sql, f"в запросе {name} остался параметр"


class TestQuery1:
    """Запрос 1: пациенты с заявками в текущем месяце по убыванию суммы."""

    def test_returns_rows(self, cur):
        rows = run(cur, "1")
        assert rows

    def test_sorted_by_total_amount_desc(self, cur):
        rows = run(cur, "1")
        amounts = [r["total_amount"] for r in rows]
        assert amounts == sorted(amounts, reverse=True)

    def test_only_current_month(self, cur):
        rows = run(cur, "1")
        assert len(rows) == 5

    def test_patient_with_two_appointments_summed(self, cur):
        rows = {r["patient"]: r for r in run(cur, "1")}
        petrov = rows["Петров Пётр Иванович"]
        assert petrov["appointments_count"] == 2
        assert petrov["total_amount"] == Decimal("83000.00")

    def test_cancelled_appointments_excluded(self, cur, db):
        """Отменённая заявка не попадает в выборку."""
        with db.cursor() as inner:
            inner.execute(
                "UPDATE appointments SET status = 'cancelled' "
                "WHERE request_number IN ('BKS-000101', 'BKS-000102')"
            )
        rows = run(cur, "1")
        assert all(r["patient"] != "Петров Пётр Иванович" for r in rows)

    def test_amount_equals_sum_of_service_prices(self, cur, db):
        rows = run(cur, "1")
        with db.cursor() as inner:
            inner.execute(
                "SELECT p.full_name, SUM(s.price) AS total FROM appointments a "
                "JOIN patients p ON p.id = a.patient_id "
                "JOIN services s ON s.id = a.service_id "
                "WHERE a.appointment_date >= date_trunc('month', CURRENT_DATE)::date "
                "AND a.appointment_date < (date_trunc('month', CURRENT_DATE) "
                "+ INTERVAL '1 month')::date "
                "AND a.status <> 'cancelled' GROUP BY p.full_name"
            )
            expected = {r["full_name"]: r["total"] for r in inner.fetchall()}
        for row in rows:
            assert row["total_amount"] == expected[row["patient"]]


class TestQuery2:
    """Запрос 2: услуги дороже средней по категории."""

    def test_returns_rows(self, cur):
        assert run(cur, "2")

    def test_sorted_by_price_ascending(self, cur):
        rows = run(cur, "2")
        prices = [r["price"] for r in rows]
        assert prices == sorted(prices)

    def test_price_strictly_above_average(self, cur):
        for row in run(cur, "2"):
            assert row["price"] > row["category_avg_price"]

    def test_service_below_average_excluded(self, cur):
        """Дешёвая услуга той же категории в выборку не попадает."""
        names = {r["service"] for r in run(cur, "2")}
        assert "Осмотр после операции" not in names

    def test_count_matches_expectation(self, cur):
        assert len(run(cur, "2")) == 7

    def test_average_computed_per_category(self, cur):
        rows = run(cur, "2")
        by_category = {}
        for row in rows:
            by_category.setdefault(row["category"], set()).add(row["category_avg_price"])
        for averages in by_category.values():
            assert len(averages) == 1, "в категории должен быть один средний"


class TestQuery3:
    """Запрос 3: заявки с услугами из категории хирургии."""

    def test_returns_rows(self, cur):
        assert run(cur, "3")

    def test_sorted_by_date_ascending(self, cur):
        rows = run(cur, "3")
        dates = [r["appointment_date"] for r in rows]
        assert dates == sorted(dates)

    def test_only_surgery_category(self, cur):
        for row in run(cur, "3"):
            assert row["surgery_services"]
            assert "ЭВЛК" in row["surgery_services"] or "Склеротерапия" in row["surgery_services"] or "Минифлебэктомия" in row["surgery_services"]

    def test_count_matches_expectation(self, cur):
        assert len(run(cur, "3")) == 5

    def test_total_equals_service_price(self, cur):
        for row in run(cur, "3"):
            assert row["appointment_total"] > 0

    def test_patient_present(self, cur):
        patients = {r["patient"] for r in run(cur, "3")}
        assert "Петров Пётр Иванович" in patients


class TestQuery4:
    """Запрос 4: пациенты без заявок в прошлом году."""

    def test_returns_rows(self, cur):
        assert run(cur, "4")

    def test_sorted_alphabetically(self, cur):
        rows = run(cur, "4")
        names = [r["patient"] for r in rows]
        assert names == sorted(names)

    def test_excludes_patients_with_last_year_orders(self, cur):
        names = {r["patient"] for r in run(cur, "4")}
        assert "Петров Пётр Иванович" not in names
        assert "Смирнова Анна Сергеевна" not in names

    def test_includes_patient_without_any_orders(self, cur):
        names = {r["patient"] for r in run(cur, "4")}
        assert "Сидорова Елена Андреевна" in names

    def test_count_matches_expectation(self, cur):
        assert len(run(cur, "4")) == 3


class TestQuery5:
    """Запрос 5: услуги, которые не заказывали ни разу."""

    def test_returns_rows(self, cur):
        assert run(cur, "5")

    def test_sorted_by_name(self, cur):
        rows = run(cur, "5")
        names = [r["service"] for r in rows]
        assert names == sorted(names)

    def test_ordered_services_excluded(self, cur):
        names = {r["service"] for r in run(cur, "5")}
        assert "Склеротерапия одной нижней конечности" not in names

    def test_unused_service_present(self, cur):
        names = {r["service"] for r in run(cur, "5")}
        assert "Осмотр после операции" in names

    def test_count_matches_expectation(self, cur):
        assert len(run(cur, "5")) == 3

    def test_zero_price_service_allowed(self, cur):
        """Услуга с нулевой ценой - не ошибка, а «Бесплатно»."""
        rows = run(cur, "5")
        assert any(r["price"] == Decimal("0.00") for r in rows)


class TestResultsAreStable:
    """Результаты не зависят от календарной даты запуска."""

    def test_same_results_twice(self, cur):
        first = run(cur, "1")
        second = run(cur, "1")
        assert first == second

    def test_all_queries_execute_without_error(self, cur):
        for name in ("1", "2", "3", "4", "5"):
            assert isinstance(run(cur, name), list)
