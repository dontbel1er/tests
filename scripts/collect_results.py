"""
Сбор результатов для тестового отчёта.

Запуск:  python scripts/collect_results.py

Скрипт выполняет пять SQL-запросов задания и сохраняет фактические выводы в
results/. Эти данные подставляются в отчёт, поэтому числа в отчёте и в
реальном прогоне всегда совпадают.

Запросы выполняются на двух базах:

  doctorfomin_db   боевая база клиники с реальными заявками. Именно эти
                   результаты показывает отчёт: их получит проверяющий,
                   выполнив запросы в pgAdmin;
  fomin_test_db    рабочая база с синтетическими данными. На ней работают
                   автотесты, её результаты приводятся для сравнения.

Проверки ограничений из sql/checks.sql выполняются на отдельной базе
fomin_checks_db, чтобы боевая база не затрагивалась.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import subprocess
import sys

import psycopg
from psycopg.rows import dict_row

ROOT = pathlib.Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
RESULTS = ROOT / "results"

PRODUCTION_DB = "doctorfomin_db"
TEST_DB = "fomin_test_db"
CHECKS_DB = "fomin_checks_db"

PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"


def params(dbname="postgres"):
    """Параметры подключения: из окружения или из backend/.env проекта."""
    sys.path.insert(0, str(ROOT / "tests"))
    from db_settings import conn_params

    return conn_params(dbname)


def drop_db(admin, name: str) -> None:
    """Удалить базу, при необходимости принудительно (PG 13+)."""
    try:
        admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    except psycopg.errors.SyntaxError:
        admin.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = %s",
            (name,),
        )
        admin.execute(f'DROP DATABASE IF EXISTS "{name}"')


def rebuild_db(name: str, files: tuple[str, ...]) -> None:
    """Пересоздать базу из указанных SQL-файлов."""
    admin = psycopg.connect(**params(), autocommit=True)
    drop_db(admin, name)
    admin.execute(f'CREATE DATABASE "{name}"')
    admin.close()

    conn = psycopg.connect(**params(name), autocommit=True)
    for item in files:
        conn.execute((SQL_DIR / item).read_text(encoding="utf-8"))
    conn.close()


def load_queries() -> dict[str, str]:
    """Разобрать queries.sql по маркерам ``-- N.``."""
    text = (SQL_DIR / "queries.sql").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^-- ([1-5])\. [^\n]*\n", text)
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


def run_queries(dbname: str) -> list[dict]:
    """Выполнить пять запросов на указанной базе и собрать строки."""
    queries = load_queries()
    conn = psycopg.connect(**params(dbname), autocommit=True, row_factory=dict_row)
    output = []
    with conn.cursor() as cur:
        for number in ("1", "2", "3", "4", "5"):
            cur.execute(queries[number])
            rows = cur.fetchall()
            output.append(
                {
                    "number": number,
                    "columns": [desc.name for desc in cur.description],
                    "rows": [
                        {
                            key: (str(value) if value is not None else None)
                            for key, value in row.items()
                        }
                        for row in rows
                    ],
                }
            )
    conn.close()
    return output


def run_checks() -> dict:
    """Прогнать checks.sql на отдельной базе и разобрать сообщения."""
    rebuild_db(CHECKS_DB, ("schema.sql", "seed.sql"))

    env = dict(os.environ)
    env["PGPASSWORD"] = env.get("PGPASSWORD", "temppaS123!")
    env["PGCLIENTENCODING"] = "UTF8"
    proc = subprocess.run(
        [
            PSQL,
            "-h",
            env.get("PGHOST", "127.0.0.1"),
            "-p",
            env.get("PGPORT", "5432"),
            "-U",
            env.get("PGUSER", "postgres"),
            "-d",
            CHECKS_DB,
            "-f",
            str(SQL_DIR / "checks.sql"),
        ],
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        # stderr сливается с stdout: иначе все NOTICE из psql окажутся
        # в конце, без своих заголовков
        stderr=subprocess.STDOUT,
    )
    text = proc.stdout
    checks = []
    title = ""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("===") and stripped.endswith("==="):
            title = stripped.strip("= ").strip()
            continue
        match = re.search(r"(OK|ОШИБКА):\s*(.+)$", stripped)
        if match:
            checks.append(
                {
                    "title": title,
                    "status": "OK" if match.group(1) == "OK" else "ОШИБКА",
                    "message": match.group(2).strip(),
                }
            )

    # убираем служебную базу
    admin = psycopg.connect(**params(), autocommit=True)
    drop_db(admin, CHECKS_DB)
    admin.close()

    return {"checks": checks, "raw": text}


def run_pytest() -> dict:
    """Прогнать автотесты и записать лог и JUnit-отчёт."""
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-v",
            "--junitxml=results/junit.xml",
            "--cov=app",
            "--cov-report=term-missing",
            "--cov-report=html:results/htmlcov",
        ],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "08_pytest_output.txt").write_text(
        proc.stdout + proc.stderr, encoding="utf-8"
    )
    summary = ""
    for line in (proc.stdout + proc.stderr).splitlines():
        if re.search(r"\d+ passed", line):
            summary = line.strip()
    return {
        "summary": summary,
        "returncode": proc.returncode,
        "log": RESULTS / "08_pytest_output.txt",
    }


def main() -> None:
    RESULTS.mkdir(exist_ok=True)

    print("Пересоздаю рабочую базу с синтетическими данными...")
    rebuild_db(TEST_DB, ("schema.sql", "seed.sql"))

    print("Выполняю пять запросов на боевой базе...")
    production = run_queries(PRODUCTION_DB)
    for item in production:
        print(f"  запрос {item['number']}: {len(item['rows'])} строк")

    print("Выполняю пять запросов на рабочей базе...")
    test = run_queries(TEST_DB)
    for item in test:
        print(f"  запрос {item['number']}: {len(item['rows'])} строк")

    print("Прогоняю проверки ограничений...")
    checks = run_checks()
    ok_count = sum(1 for c in checks["checks"] if c["status"] == "OK")
    print(f"  проверок: {ok_count} из {len(checks['checks'])} успешны")
    (RESULTS / "07_checks_output.txt").write_text(checks["raw"], encoding="utf-8")

    print("Прогоняю автотесты...")
    pytest_result = run_pytest()
    print(f"  {pytest_result['summary']}")

    data = {
        "queries": production,
        "queries_test_db": test,
        "checks": checks["checks"],
        "pytest": pytest_result["summary"],
    }
    (RESULTS / "query_results.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(f"\nРезультаты сохранены в {RESULTS}")


if __name__ == "__main__":
    main()
