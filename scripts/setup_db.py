"""
Подготовка рабочей базы для ручной работы в pgAdmin.

Запуск:  python scripts/setup_db.py

Создаёт базу fomin_test_db по файлам sql/schema.sql и sql/seed.sql и
загружает в неё тестовые данные. Это та база, на которой выполняются пять
SQL-запросов задания, поэтому её нужно поднять перед тем, как открыть
запросы в pgAdmin.

Скрипт идемпотентен: база пересоздаётся, если она уже существует.
"""

from __future__ import annotations

import os
import pathlib
import sys

import psycopg

ROOT = pathlib.Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
TEST_DB = "fomin_test_db"


def params(dbname="postgres"):
    """Параметры подключения: из окружения или из backend/.env проекта."""
    sys.path.insert(0, str(ROOT / "tests"))
    from db_settings import conn_params

    return conn_params(dbname)


def drop_database(admin) -> None:
    try:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
    except psycopg.errors.SyntaxError:
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (TEST_DB,),
        )
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}"')


def main() -> None:
    admin = psycopg.connect(**params(), autocommit=True)
    drop_database(admin)
    admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    admin.close()

    conn = psycopg.connect(**params(TEST_DB), autocommit=True)
    for name in ("schema.sql", "seed.sql"):
        conn.execute((SQL_DIR / name).read_text(encoding="utf-8"))
    conn.close()

    print(f'База "{TEST_DB}" создана и заполнена.')
    print("Подключитесь к ней в pgAdmin и выполняйте запросы из sql/queries.sql.")
    print()
    print("Базы проекта:")
    print("  fomin_test_db      - рабочая: пять запросов задания и отчёт")
    print("  doctorfomin_db     - боевая база клиники (для сравнения)")
    print("  fomin_api_test_db  - создаётся и удаляется автотестами")
    print("  fomin_sql_test_db  - создаётся и удаляется автотестами")


if __name__ == "__main__":
    main()
