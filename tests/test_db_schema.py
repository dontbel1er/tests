# -*- coding: utf-8 -*-
"""Тесты схемы и ограничений тестовой БД клиники.

Проверяется всё, что описано в отчёте: ограничения целостности, внешние
ключи, индексы и качество данных. Тесты работают с базой
``fomin_test_db`` - той же, что и для SQL-запросов.
"""

import pathlib
import re

import psycopg
import pytest
from psycopg.rows import dict_row

from test_sql_queries import SQL_DIR, TEST_DB, admin_conn, _drop

BUILD_FILES = ("schema.sql", "seed.sql")


@pytest.fixture(scope="module")
def db():
    """База с нормализованной схемой."""
    admin = admin_conn()
    _drop(admin)
    admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    admin.close()

    info = admin_conn().info
    conn = psycopg.connect(
        host=info.host,
        port=info.port,
        user=info.user,
        password=info.password,
        dbname=TEST_DB,
        connect_timeout=10,
        autocommit=True,
        row_factory=dict_row,
    )
    for name in BUILD_FILES:
        conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
    yield conn
    conn.close()

    admin = admin_conn()
    _drop(admin)
    admin.close()


@pytest.fixture()
def cur(db):
    """Курсор на чистой базе."""
    with db.cursor() as cursor:
        cursor.execute(
            "TRUNCATE appointments, services, service_categories, patients, users "
            "RESTART IDENTITY CASCADE"
        )
        for name in BUILD_FILES:
            cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))
    with db.cursor() as cursor:
        yield cursor


class TestTables:
    """Состав таблиц."""

    @pytest.mark.parametrize(
        "table",
        ["service_categories", "services", "patients", "users", "appointments"],
    )
    def test_table_exists(self, cur, table):
        cur.execute(
            "SELECT count(*) AS n FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_name = %s",
            (table,),
        )
        assert cur.fetchone()["n"] == 1

    def test_schema_has_no_extra_tables(self, cur):
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' ORDER BY table_name"
        )
        names = {r["table_name"] for r in cur.fetchall()}
        assert names == {
            "service_categories",
            "services",
            "patients",
            "users",
            "appointments",
        }


class TestForeignKeys:
    """Внешние ключи и каскады."""

    @pytest.mark.parametrize(
        "table,column,target",
        [
            ("services", "category_id", "service_categories"),
            ("appointments", "patient_id", "patients"),
            ("appointments", "service_id", "services"),
        ],
    )
    def test_foreign_key_exists(self, cur, table, column, target):
        cur.execute(
            """
            SELECT tc.constraint_name, ccu.table_name AS target
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
              ON kcu.constraint_name = tc.constraint_name
            JOIN information_schema.constraint_column_usage ccu
              ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
              AND tc.table_name = %s AND kcu.column_name = %s
            """,
            (table, column),
        )
        rows = cur.fetchall()
        assert rows, f"нет внешнего ключа {table}.{column}"
        assert rows[0]["target"] == target

    def test_unknown_service_rejected(self, cur):
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) VALUES (1, 9999, CURRENT_DATE, '10:00', 'BKS-FK1')"
            )

    def test_unknown_patient_rejected(self, cur):
        with pytest.raises(psycopg.errors.ForeignKeyViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) VALUES (9999, 1, CURRENT_DATE, '10:00', 'BKS-FK2')"
            )

    def test_service_with_appointments_cannot_be_deleted(self, cur):
        with pytest.raises(psycopg.errors.RestrictViolation):
            cur.execute("DELETE FROM services WHERE id = 9")

    def test_patient_with_appointments_cannot_be_deleted(self, cur):
        with pytest.raises(psycopg.errors.RestrictViolation):
            cur.execute("DELETE FROM patients WHERE id = 1")


class TestChecks:
    """Ограничения CHECK."""

    def test_invalid_status_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number, status) "
                "VALUES (1, 1, CURRENT_DATE, '10:00', 'BKS-CHK1', 'archived')"
            )

    def test_out_of_hours_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) VALUES (1, 1, CURRENT_DATE, '20:00', 'BKS-CHK2')"
            )

    def test_not_full_hour_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) VALUES (1, 1, CURRENT_DATE, '10:30', 'BKS-CHK3')"
            )

    def test_negative_price_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO services (category_id, name, price) VALUES (1, 'Услуга', -1)"
            )

    def test_invalid_phone_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO patients (full_name, phone, email) "
                "VALUES ('Тест', '12345', 'test@example.com')"
            )

    def test_invalid_email_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO patients (full_name, phone, email) "
                "VALUES ('Тест', '+79001112233', 'не-почта')"
            )

    def test_invalid_role_rejected(self, cur):
        with pytest.raises(psycopg.errors.CheckViolation):
            cur.execute(
                "INSERT INTO users (login, password_hash, full_name, role) "
                "VALUES ('x', 'h', 'X', 'root')"
            )

    def test_zero_price_allowed(self, cur):
        """Нулевая цена - это «Бесплатно», ошибкой не считается."""
        cur.execute(
            "INSERT INTO services (category_id, name, price) VALUES (1, 'Бесплатная услуга', 0)"
        )
        cur.execute("SELECT count(*) AS n FROM services WHERE price = 0")
        assert cur.fetchone()["n"] == 2


class TestUniqueConstraints:
    """Уникальность ключей."""

    def test_duplicate_request_number_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) VALUES (1, 1, CURRENT_DATE, '10:00', 'BKS-000101')"
            )

    def test_duplicate_phone_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO patients (full_name, phone, email) "
                "VALUES ('Дубль', '+79001111111', 'new@example.com')"
            )

    def test_duplicate_email_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO patients (full_name, phone, email) "
                "VALUES ('Дубль', '+79009999999', 'petrov@example.com')"
            )

    def test_duplicate_category_name_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO service_categories (name) VALUES ('Консультация и диагностика')"
            )

    def test_duplicate_service_in_category_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO services (category_id, name, price) "
                "SELECT category_id, name, price FROM services WHERE id = 1"
            )

    def test_duplicate_login_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO users (login, password_hash, full_name) "
                "VALUES ('admin', 'hash', 'Дубль')"
            )


class TestSlotUniqueness:
    """Один слот - одна активная заявка."""

    def test_same_slot_rejected(self, cur):
        with pytest.raises(psycopg.errors.UniqueViolation):
            cur.execute(
                "INSERT INTO appointments (patient_id, service_id, appointment_date, "
                "appointment_time, request_number) "
                "VALUES (2, 2, "
                "(date_trunc('month', CURRENT_DATE) + INTERVAL '3 days')::date, '09:00', 'BKS-SLOT1')"
            )

    def test_cancelled_does_not_block_slot(self, cur):
        """Отменённая заявка освобождает слот для другой."""
        cur.execute(
            "INSERT INTO appointments (patient_id, service_id, appointment_date, "
            "appointment_time, request_number, status) "
            "VALUES (2, 2, "
            "(date_trunc('month', CURRENT_DATE) + INTERVAL '26 days')::date, '09:00', 'BKS-SLOT2', 'cancelled')"
        )
        cur.execute(
            "INSERT INTO appointments (patient_id, service_id, appointment_date, "
            "appointment_time, request_number) "
            "VALUES (3, 2, "
            "(date_trunc('month', CURRENT_DATE) + INTERVAL '26 days')::date, '09:00', 'BKS-SLOT3')"
        )
        cur.execute("SELECT count(*) AS n FROM appointments WHERE request_number = 'BKS-SLOT3'")
        assert cur.fetchone()["n"] == 1

    def test_different_slot_allowed(self, cur):
        cur.execute(
            "INSERT INTO appointments (patient_id, service_id, appointment_date, "
            "appointment_time, request_number) "
            "VALUES (2, 2, "
            "(date_trunc('month', CURRENT_DATE) + INTERVAL '25 days')::date, '09:00', 'BKS-SLOT4')"
        )
        cur.execute("SELECT count(*) AS n FROM appointments WHERE request_number = 'BKS-SLOT4'")
        assert cur.fetchone()["n"] == 1


class TestIndexes:
    """Индексы, нужные для типовых запросов."""

    @pytest.mark.parametrize(
        "index",
        [
            "idx_appointments_date",
            "idx_appointments_number",
            "idx_appointments_patient",
            "idx_appointments_service",
            "idx_appointments_status",
            "idx_patients_name",
            "idx_services_category",
            "idx_services_price",
            "uq_appointments_slot",
        ],
    )
    def test_index_exists(self, cur, index):
        cur.execute("SELECT count(*) AS n FROM pg_indexes WHERE indexname = %s", (index,))
        assert cur.fetchone()["n"] == 1, f"нет индекса {index}"

    def test_slot_index_is_partial(self, cur):
        """Индекс слота действует только на активные заявки."""
        cur.execute(
            "SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_appointments_slot'"
        )
        definition = cur.fetchone()["indexdef"]
        assert "UNIQUE" in definition
        assert "cancelled" in definition


class TestDataQuality:
    """Качество загруженных данных."""

    def test_no_orphan_records(self, cur):
        cur.execute(
            "SELECT count(*) AS n FROM appointments a "
            "LEFT JOIN patients p ON p.id = a.patient_id WHERE p.id IS NULL"
        )
        assert cur.fetchone()["n"] == 0

    def test_all_statuses_valid(self, cur):
        cur.execute(
            "SELECT count(*) AS n FROM appointments "
            "WHERE status NOT IN ('pending', 'confirmed', 'cancelled')"
        )
        assert cur.fetchone()["n"] == 0

    def test_appointment_times_within_hours(self, cur):
        cur.execute(
            "SELECT count(*) AS n FROM appointments "
            "WHERE EXTRACT(HOUR FROM appointment_time) NOT BETWEEN 9 AND 18"
        )
        assert cur.fetchone()["n"] == 0

    def test_no_duplicate_slots(self, cur):
        cur.execute(
            "SELECT count(*) AS n FROM ("
            "  SELECT appointment_date, appointment_time FROM appointments "
            "  WHERE status <> 'cancelled' "
            "  GROUP BY appointment_date, appointment_time HAVING count(*) > 1"
            ") t"
        )
        assert cur.fetchone()["n"] == 0

    def test_all_services_have_category(self, cur):
        cur.execute(
            "SELECT count(*) AS n FROM services s "
            "LEFT JOIN service_categories c ON c.id = s.category_id WHERE c.id IS NULL"
        )
        assert cur.fetchone()["n"] == 0

    def test_volumes_match_seed(self, cur):
        cur.execute(
            "SELECT (SELECT count(*) FROM service_categories) AS categories, "
            "(SELECT count(*) FROM services) AS services, "
            "(SELECT count(*) FROM patients) AS patients, "
            "(SELECT count(*) FROM users) AS users, "
            "(SELECT count(*) FROM appointments) AS appointments"
        )
        row = cur.fetchone()
        assert row["categories"] == 3
        assert row["services"] == 15
        assert row["patients"] == 6
        assert row["users"] == 2
        assert row["appointments"] == 12

    def test_dates_relative_to_current_date(self, cur):
        """Заявки прошлого года действительно в прошлом году."""
        cur.execute(
            "SELECT count(*) AS n FROM appointments "
            "WHERE appointment_date >= date_trunc('year', CURRENT_DATE)::date "
            "AND appointment_date < (date_trunc('year', CURRENT_DATE) + INTERVAL '1 year')::date"
        )
        assert cur.fetchone()["n"] >= 6


class TestSchemaFile:
    """Файл схемы самодостаточен."""

    def test_schema_file_is_readable(self):
        text = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
        assert "CREATE TABLE" in text

    def test_schema_declares_all_tables(self):
        text = (SQL_DIR / "schema.sql").read_text(encoding="utf-8")
        for table in ("service_categories", "services", "patients", "users", "appointments"):
            assert re.search(rf"CREATE TABLE {table}\b", text), f"нет таблицы {table}"

    def test_project_schema_matches_backend(self):
        """Схема для API-тестов совпадает с боевой схемой проекта."""
        project = (
            SQL_DIR / "schema_project.sql"
        ).read_text(encoding="utf-8")
        backend = pathlib.Path(
            r"C:\Users\Gditneverends\Desktop\drfomin-fullstack-master\backend\app\db.py"
        ).read_text(encoding="utf-8")
        for column in (
            "patient_name",
            "phone",
            "email",
            "appointment_date",
            "appointment_time",
            "service",
            "request_number",
            "status",
        ):
            assert column in project, f"в схеме проекта нет поля {column}"
            assert column in backend, f"в коде проекта нет поля {column}"
