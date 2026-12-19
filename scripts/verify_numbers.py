"""
Сверка чисел в отчёте с фактическим состоянием.

Запуск:  python scripts/verify_numbers.py

Скрипт проверяет, что данные в отчёте «Тестовое задание-2 (отчёт).docx»
совпадают с тем, что реально показывает psql на боевой базе и что реально
выдаёт pytest. Это нужно, чтобы скриншоты и таблицы отчёта не расходились.
"""

from __future__ import annotations

import pathlib
import re
import subprocess
import sys

import docx

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).resolve().parent.parent
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"
DB = "doctorfomin_db"

sys.path.insert(0, str(ROOT / "tests"))
from db_settings import conn_params  # noqa: E402


def psql(sql: str) -> list[str]:
    """Выполнить SQL и вернуть строки результата (через файл - иначе кириллица ломается)."""
    import os
    import tempfile

    params = conn_params(DB)
    env = dict(os.environ)
    if params.get("password"):
        env["PGPASSWORD"] = params["password"]
    env["PGCLIENTENCODING"] = "UTF8"

    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False, encoding="utf-8") as fh:
        fh.write(sql)
        path = fh.name
    try:
        out = subprocess.run(
            [
                PSQL,
                "-h", params["host"],
                "-p", str(params["port"]),
                "-U", params["user"],
                "-d", DB,
                "-t", "-A", "-F", "|",
                "-f", path,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    finally:
        os.unlink(path)
    return [line for line in out.stdout.splitlines() if line.strip()]


def scalar(sql: str) -> str:
    rows = psql(sql)
    return rows[0].strip() if rows else ""


def find_table(document, header: list[str]) -> list:
    """Найти таблицу по шапке."""
    for table in document.tables:
        if [c.text.strip() for c in table.rows[0].cells] == header:
            return table
    return []


def main() -> None:
    doc = docx.Document(ROOT / "Тестовое задание-2 (отчёт).docx")
    problems: list[str] = []

    # ---------------------------------------------- состав боевой базы
    counts = scalar(
        "SELECT (SELECT count(*) FROM service_categories) || '|' "
        "|| (SELECT count(*) FROM services) || '|' "
        "|| (SELECT count(*) FROM patients) || '|' "
        "|| (SELECT count(*) FROM users) || '|' "
        "|| (SELECT count(*) FROM appointments)"
    )
    cats, services, patients, users, appointments = counts.split("|")
    print(f"Боевая база: {cats} категорий, {services} услуг, {patients} пациентов, "
          f"{users} пользователей, {appointments} заявок")

    # ---------------------------------------------- покрытие кода
    coverage_log = ROOT / "results" / "08_pytest_output.txt"
    coverage: dict[str, tuple[int, int, int]] = {}
    if coverage_log.exists():
        text = coverage_log.read_text(encoding="utf-8")
        for line in text.splitlines():
            # формат: <путь>\app\<файл>.py   Stmts   Miss   Cover%   Missing
            m = re.match(
                r"^.*[\\/]app[\\/](.+?\.py)\s+(\d+)\s+(\d+)\s+(\d+)%",
                line,
            )
            if m:
                name = m.group(1).replace("\\", "/")
                coverage[name] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
            m = re.match(r"^TOTAL\s+(\d+)\s+(\d+)\s+(\d+)%", line)
            if m:
                coverage["__TOTAL__"] = (int(m.group(1)), int(m.group(2)), int(m.group(3)))

    table = find_table(doc, ["Модуль", "Строк", "Покрытие"])
    if not table:
        problems.append("не найдена таблица покрытия")
    else:
        for row in table.rows[1:]:
            module = row.cells[0].text.strip()
            if module == "Всего":
                continue
            name = module.replace("app/", "").replace("app\\", "").replace("\\", "/")
            stmts = row.cells[1].text.strip()
            percent = row.cells[2].text.strip().rstrip("%")
            if name in coverage:
                real_stmts, real_miss, real_pct = coverage[name]
                if int(stmts) != real_stmts or int(percent) != real_pct:
                    problems.append(
                        f"покрытие {name}: в отчёте {stmts} строк / {percent}%, "
                        f"фактически {real_stmts} строк / {real_pct}%"
                    )
                else:
                    print(f"покрытие {name}: {percent}% - совпадает")
            else:
                problems.append(f"покрытие {name}: нет данных в логе прогона")

        total_row = table.rows[-1]
        if total_row.cells[0].text.strip() == "Всего":
            stmts = total_row.cells[1].text.strip()
            percent = total_row.cells[2].text.strip().rstrip("%")
            if "__TOTAL__" in coverage:
                real_stmts, _, real_pct = coverage["__TOTAL__"]
                if int(stmts) != real_stmts or int(percent) != real_pct:
                    problems.append(
                        f"итоговое покрытие: в отчёте {stmts} / {percent}%, "
                        f"фактически {real_stmts} / {real_pct}%"
                    )
                else:
                    print(f"итоговое покрытие: {percent}% - совпадает")
            else:
                problems.append("итоговое покрытие: нет данных в логе прогона")

    # ---------------------------------------------- число автотестов
    pytest_log = ROOT / "results" / "08_pytest_output.txt"
    if pytest_log.exists():
        text = pytest_log.read_text(encoding="utf-8")
        m = re.search(r"(\d+) passed", text)
        if m:
            real_total = int(m.group(1))
            table = find_table(doc, ["Файл", "Проверок", "Что проверяет"])
            report_total = 0
            for row in table.rows[1:]:
                n = row.cells[1].text.strip()
                if n.isdigit():
                    report_total += int(n)
            print(f"автотесты: в отчёте {report_total}, фактически {real_total}")
            if report_total != real_total:
                problems.append(f"число автотестов: в отчёте {report_total}, фактически {real_total}")

    # ---------------------------------------------- проверки ограничений
    checks_log = ROOT / "results" / "07_checks_output.txt"
    if checks_log.exists():
        text = checks_log.read_text(encoding="utf-8")
        ok_count = len(re.findall(r"OK:", text))
        err_count = len(re.findall(r"ОШИБКА:", text))
        table = find_table(doc, ["№", "Проверка", "Результат"])
        report_rows = len(table.rows) - 1 if table else 0
        report_ok = sum(
            1 for row in table.rows[1:] if row.cells[2].text.strip() == "OK"
        ) if table else 0
        print(f"проверки ограничений: в отчёте {report_rows} (успешных {report_ok}), "
              f"фактически {ok_count + err_count} (успешных {ok_count})")
        if report_rows != ok_count + err_count:
            problems.append(
                f"число проверок: в отчёте {report_rows}, фактически {ok_count + err_count}"
            )
        if report_ok != ok_count:
            problems.append(f"успешных проверок: в отчёте {report_ok}, фактически {ok_count}")

    # ---------------------------------------------- состав базы в отчёте
    text = "\n".join(p.text for p in doc.paragraphs)
    for pattern, expected in (
        (r"(\d+) категори[ий], (\d+) услуг, (\d+) пациент", (cats, services, patients)),
    ):
        m = re.search(pattern, text)
        if m:
            found = tuple(m.groups())
            if found != expected:
                problems.append(
                    f"состав базы в тексте отчёта: {found}, фактически {expected}"
                )
            else:
                print(f"состав базы в тексте: {found} - совпадает")

    print()
    if problems:
        print("РАСХОЖДЕНИЯ:")
        for item in problems:
            print(f"  - {item}")
        raise SystemExit(1)
    print("ИТОГ: все числа в отчёте совпадают с фактическим состоянием")


if __name__ == "__main__":
    main()
