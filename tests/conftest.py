# -*- coding: utf-8 -*-
"""Общие фикстуры pytest для тестов бэкенда клиники Доктора Фомина.

Тесты работают с отдельной базой ``fomin_api_test_db``. Её схема повторяет
боевую схему проекта (sql/schema_project.sql), поэтому автотесты проверяют
бэкенд в том виде, в каком он написан. Данные берутся из
sql/seed_project.sql; хеш пароля администратора проставляется настоящим
кодом приложения, поэтому вход проверяется по-настоящему.

Параметры подключения берутся из переменных окружения:
``PGHOST``, ``PGPORT``, ``PGUSER``, ``PGPASSWORD``, ``PGDATABASE``.
"""

import os
import pathlib
import sys

import psycopg
import pytest
from psycopg.rows import dict_row

from db_settings import BACKEND_DIR, conn_params

ROOT = pathlib.Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"

TEST_DB = os.environ.get("FOMIN_API_TEST_DB", "fomin_api_test_db")
SCHEMA_FILE = "schema_project.sql"
SEED_FILE = "seed_project.sql"

# Тесты работают с тестовой базой, а не с боевой
os.environ.setdefault("DB_DATABASE", TEST_DB)
os.environ.setdefault("ENABLE_NOTIFICATIONS", "false")

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def _drop_test_db(admin):
    """Удалить тестовую БД, при необходимости принудительно (PG 13+)."""
    try:
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
    except psycopg.errors.SyntaxError:
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (TEST_DB,),
        )
        admin.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}"')


def _set_admin_password(conn):
    """Проставить настоящий хеш пароля администратора.

    Хеш считается тем же кодом, что и в боевом приложении
    (``app.security.hash_password``), поэтому тесты входа используют
    настоящий механизм проверки, а не заглушку.
    """
    from app.security import hash_password

    digest = hash_password("admin123")
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE users SET password_hash = %s WHERE login = 'admin'",
            (digest,),
        )


@pytest.fixture(scope="session")
def db():
    """Сеансовое подключение к тестовой базе."""
    admin = psycopg.connect(**conn_params(), autocommit=True)
    _drop_test_db(admin)
    admin.execute(f'CREATE DATABASE "{TEST_DB}"')
    admin.close()

    conn = psycopg.connect(**conn_params(TEST_DB), autocommit=True, row_factory=dict_row)
    schema = (SQL_DIR / SCHEMA_FILE).read_text(encoding="utf-8")
    conn.execute(schema)
    yield conn
    conn.close()

    admin = psycopg.connect(**conn_params(), autocommit=True)
    _drop_test_db(admin)
    admin.close()


@pytest.fixture()
def clean_db(db):
    """База с чистыми таблицами перед каждым тестом."""
    with db.cursor() as cur:
        cur.execute("TRUNCATE appointments, users RESTART IDENTITY CASCADE")
        cur.execute((SQL_DIR / SEED_FILE).read_text(encoding="utf-8"))
    # после перезагрузки seed хеш пароля снова нужно заменить на настоящий
    _set_admin_password(db)
    return db


@pytest.fixture()
def client(clean_db):
    """Тестовый клиент FastAPI с подменённой зависимостью подключения к БД."""
    from app.db import get_db
    from app.main import app

    from asgi_client import ASGIClient

    def override_get_db():
        yield clean_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield ASGIClient(app)
    finally:
        app.dependency_overrides.clear()


@pytest.fixture()
def admin_token(client):
    """Действительный JWT администратора, полученный через /api/auth/login."""
    response = client.post(
        "/api/auth/login",
        json={"login": "admin", "password": "admin123"},
    )
    assert response.status_code == 200, response.text
    # контракт API: поля JSON в camelCase
    return response.json()["accessToken"]


@pytest.fixture()
def auth(admin_token):
    """Заголовок Authorization с токеном администратора."""
    return {"Authorization": f"Bearer {admin_token}"}
