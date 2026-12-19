# -*- coding: utf-8 -*-
"""Параметры подключения к PostgreSQL для автотестов.

Пароль берётся из переменной окружения ``PGPASSWORD``, а если она не задана -
из файла ``backend/.env`` проекта-источника. Поэтому тесты запускаются обычной
командой ``pytest -v``, без дополнительной настройки окружения.

Переопределить любой параметр можно переменной окружения:
``PGHOST``, ``PGPORT``, ``PGUSER``, ``PGPASSWORD``, ``PGDATABASE``.
"""

from __future__ import annotations

import os
import pathlib

# Бэкенд проекта-источника: тестируем исключительно drfomin-fullstack-master
BACKEND_DIR = pathlib.Path(
    os.environ.get(
        "FOMIN_BACKEND_DIR",
        r"C:\Users\Gditneverends\Desktop\drfomin-fullstack-master\backend",
    )
)

DEFAULT_PASSWORD = "temppaS123!"


def read_env_file() -> dict[str, str]:
    """Прочитать пары KEY=VALUE из backend/.env проекта."""
    values: dict[str, str] = {}
    env_file = BACKEND_DIR / ".env"
    if not env_file.exists():
        return values
    for line in env_file.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        values[key.strip()] = value.strip()
    return values


def conn_params(dbname: str | None = None) -> dict:
    """Параметры подключения к PostgreSQL."""
    env_file = read_env_file()

    def value(name: str, default: str) -> str:
        return os.environ.get(name) or env_file.get(name) or default

    params = {
        "host": value("PGHOST", env_file.get("DB_HOST", "127.0.0.1")),
        "port": int(value("PGPORT", str(env_file.get("DB_PORT", "5432")))),
        "user": value("PGUSER", env_file.get("DB_USER", "postgres")),
        "dbname": dbname or value("PGDATABASE", "postgres"),
        "connect_timeout": 10,
    }
    password = (
        os.environ.get("PGPASSWORD")
        or env_file.get("DB_PASSWORD")
        or DEFAULT_PASSWORD
    )
    if password:
        params["password"] = password
    return params
