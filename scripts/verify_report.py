"""Сверка таблиц отчёта с фактическим выводом psql по боевой базе."""

import io
import json
import pathlib
import re
import subprocess
import sys

import docx

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(r"C:\Users\Gditneverends\Desktop\test")
PSQL = r"C:\Program Files\PostgreSQL\18\bin\psql.exe"
DB = "doctorfomin_db"


def psql(sql):
    """Выполнить SQL и вернуть строки результата.

    Запрос передаётся через файл, а не через -c: многострочный SQL с
    кириллицей в аргументе командной строки psql кодируется неверно.
    """
    import os
    import tempfile

    sys.path.insert(0, str(ROOT / "tests"))
    from db_settings import conn_params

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


sql_text = (ROOT / "sql" / "queries.sql").read_text(encoding="utf-8")
parts = re.split(r"(?m)^-- ([1-5])\. [^\n]*\n", sql_text)
queries = {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}

doc = docx.Document(ROOT / "Тестовое задание-2 (отчёт).docx")
tables = doc.tables

# находим таблицы результатов по шапкам
result_tables = {}
for t in tables:
    hdr = [c.text for c in t.rows[0].cells]
    key = None
    if hdr == ["id", "Пациент", "Заявок", "Сумма, руб."]:
        key = "1"
    elif hdr and hdr[0] == "id" and len(hdr) == 5:
        key = "2"
    elif hdr and hdr[0] == "id" and len(hdr) == 6:
        key = "3"
    elif hdr == ["id", "Пациент"]:
        key = "4"
    elif hdr == ["id", "Услуга", "Категория", "Цена, руб."]:
        key = "5"
    if key:
        result_tables[key] = t

ok = True
for number in ("1", "2", "3", "4", "5"):
    fact = psql(queries[number])
    table = result_tables.get(number)
    if table is None:
        print(f"запрос {number}: таблица не найдена в отчёте")
        ok = False
        continue
    report_rows = [
        [c.text for c in row.cells] for row in table.rows[1:]
    ]

    # нормализуем: число -> без пробелов, даты и время
    def norm(value):
        return value.replace(" ", "").replace(" ", "").strip()

    fact_norm = [norm(line) for line in fact]
    report_norm = [
        [norm(c) for c in row] for row in report_rows
    ]

    # psql -t -A -F | печатает NULL как пустое поле
    def as_row(line):
        parts = line.split("|")
        return [p.strip() for p in parts]

    fact_rows = [as_row(line) for line in fact_norm]
    # приводим к одной длине
    width = len(report_rows[0]) if report_rows else 0
    fixed = []
    for row in fact_rows:
        row = row + [""] * (width - len(row))
        fixed.append([norm(c) for c in row[:width]])

    # даты: отчёт печатает YYYY-MM-DD, psql то же
    same = len(fixed) == len(report_norm)
    if same:
        for f, r in zip(fixed, report_norm):
            for i, (fv, rv) in enumerate(zip(f, r)):
                if fv != rv:
                    # время в отчёте "16:00:00", в psql то же
                    if fv.rstrip() != rv.rstrip():
                        same = False
                        break
            if not same:
                break
    status = "СОВПАДАЕТ" if same else "РАСХОЖДЕНИЕ"
    print(f"запрос {number}: строк в psql {len(fact)}, в отчёте {len(report_rows)} -> {status}")
    if not same:
        ok = False
        for i in range(max(len(fixed), len(report_norm))):
            f = fixed[i] if i < len(fixed) else [""] * width
            r = report_norm[i] if i < len(report_norm) else [""] * width
            if f != r:
                print(f"   psql : {f}")
                print(f"   отчёт: {r}")
                break

print()
print("ИТОГ:", "все таблицы совпадают с боевой базой" if ok else "есть расхождения")
