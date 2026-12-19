"""
Раскладка скриншотов по папке shots с осмысленными именами.

Запуск:  python scripts/classify_shots.py

Скрипт берёт снимки из папки Pictures\\Screenshots (снятые 19.12) и
разложит их в shots/ с именами по содержимому:

  query_1..5        - pgAdmin с соответствующим запросом
  pytest            - терминал с прогоном pytest
  coverage_index    - сводка покрытия 87%
  coverage_<модуль> - страница HTML-отчёта по конкретному модулю
  checks            - вывод sql/checks.sql

Модули определяются по времени съёмки: скриншоты идут подряд, каждый
модуль открыт и прокручен.
"""

from __future__ import annotations

import csv
import datetime
import pathlib
import shutil
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

SHOTS = pathlib.Path(r"C:\Users\Gditneverends\Pictures\Screenshots")
OUT = pathlib.Path(__file__).resolve().parent.parent / "shots"

# подтверждённое вручную соответствие для pgAdmin (сняты подряд)
PGADMIN = {
    "Снимок экрана 2026-12-19 160822.png": ("query_1", "Запрос 1 в pgAdmin"),
    "Снимок экрана 2026-12-19 160923.png": ("query_2", "Запрос 2 в pgAdmin"),
    "Снимок экрана 2026-12-19 160931.png": ("query_2_code", "Запрос 2, текст SQL"),
    "Снимок экрана 2026-12-19 160952.png": ("query_1_table", "Запрос 1, таблица"),
    "Снимок экрана 2026-12-19 161028.png": ("query_3", "Запрос 3 в pgAdmin"),
    "Снимок экрана 2026-12-19 161049.png": ("query_4", "Запрос 4 в pgAdmin"),
    "Снимок экрана 2026-12-19 161108.png": ("query_5", "Запрос 5 в pgAdmin"),
    "Снимок экрана 2026-12-19 164505.png": ("coverage_index", "Сводка покрытия 87%"),
    "Снимок экрана 2026-12-19 165444.png": ("checks", "Вывод sql/checks.sql"),
    "Снимок экрана 2026-12-19 163940.png": ("pytest", "Прогон pytest"),
}

# модули HTML-отчёта покрытия: (первый снимок, название модуля)
COVERAGE_MODULES = {
    "16:44:32": ("coverage_index", "Сводка покрытия 87%"),
    "16:44:49": ("coverage_files", "Список файлов"),
    "16:44:57": ("coverage_functions", "Список функций"),
    "16:45:06": ("coverage_index2", "Сводка покрытия 87% (вкладка Classes)"),
    "16:45:22": ("coverage_init", "app/__init__.py"),
    "16:45:41": ("coverage_deps", "app/deps.py"),
    "16:45:51": ("coverage_deps_code", "app/deps.py, непокрытые строки"),
    "16:46:31": ("coverage_config", "app/config.py"),
    "16:46:38": ("coverage_config_code", "app/config.py, непокрытые строки"),
    "16:47:02": ("coverage_main", "app/main.py"),
    "16:47:10": ("coverage_main_code", "app/main.py, непокрытые строки"),
    "16:47:20": ("coverage_main_code2", "app/main.py, непокрытые строки"),
    "16:47:28": ("coverage_notifications", "app/notifications.py"),
    "16:47:37": ("coverage_notifications_code", "app/notifications.py, непокрытые строки"),
    "16:47:52": ("coverage_notifications_code2", "app/notifications.py, непокрытые строки"),
    "16:48:25": ("coverage_schemas", "app/schemas.py"),
    "16:48:32": ("coverage_schemas_code", "app/schemas.py, строки"),
    "16:48:41": ("coverage_schemas_code2", "app/schemas.py, строки"),
    "16:48:58": ("coverage_schemas_code3", "app/schemas.py, строки"),
    "16:49:12": ("coverage_security", "app/security.py"),
    "16:49:16": ("coverage_security_code", "app/security.py, строки"),
    "16:49:25": ("coverage_security_code2", "app/security.py, строки"),
    "16:50:22": ("coverage_security_code3", "app/security.py, строки"),
    "16:50:37": ("coverage_security_code4", "app/security.py, строки"),
    "16:50:45": ("coverage_routers_init", "app/routers/__init__.py"),
    "16:50:58": ("coverage_appointments", "app/routers/appointments.py"),
    "16:51:10": ("coverage_appointments_code", "app/routers/appointments.py, строки"),
    "16:51:19": ("coverage_appointments_code2", "app/routers/appointments.py, строки"),
    "16:51:33": ("coverage_appointments_code3", "app/routers/appointments.py, строки"),
    "16:51:44": ("coverage_appointments_code4", "app/routers/appointments.py, строки"),
    "16:51:54": ("coverage_appointments_code5", "app/routers/appointments.py, строки"),
    "16:52:02": ("coverage_appointments_code6", "app/routers/appointments.py, строки"),
    "16:52:12": ("coverage_appointments_code7", "app/routers/appointments.py, строки"),
    "16:52:19": ("coverage_appointments_code8", "app/routers/appointments.py, строки"),
    "16:54:31": ("coverage_auth", "app/routers/auth.py"),
}



def main() -> None:
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*.png"):
        old.unlink()

    rows = []
    files = sorted(
        (p for p in SHOTS.glob("Снимок экрана 2026-12-19 1*.png")),
        key=lambda p: p.stat().st_mtime,
    )

    used: set[str] = set()
    for path in files:
        stamp = datetime.datetime.fromtimestamp(path.stat().st_mtime)
        name = path.name
        if name in used:
            continue

        target = None
        desc = ""
        if name in PGADMIN:
            target, desc = PGADMIN[name]
        elif stamp.strftime("%H:%M:%S") in COVERAGE_MODULES:
            target, desc = COVERAGE_MODULES[stamp.strftime("%H:%M:%S")]
        else:
            # остальное: прокрутки pytest и посторонние снимки
            hhmm = stamp.strftime("%H:%M")
            if "16:39" <= hhmm < "16:44":
                target = f"pytest_scroll_{stamp:%H%M%S}"
                desc = "Прогон pytest, прокрутка"
            elif "16:44" <= hhmm < "16:54":
                target = f"coverage_extra_{stamp:%H%M%S}"
                desc = "HTML-отчёт покрытия, прокрутка"
            else:
                continue

        shutil.copy2(path, OUT / f"{target}.png")
        rows.append(
            {
                "time": stamp.strftime("%H:%M:%S"),
                "source": name,
                "saved_as": f"{target}.png",
                "description": desc,
            }
        )

    with (OUT / "manifest.csv").open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(
            fh, fieldnames=["time", "source", "saved_as", "description"]
        )
        writer.writeheader()
        writer.writerows(rows)

    print(f"разложено скриншотов: {len(rows)}")
    for row in rows:
        print(f"  {row['time']}  {row['saved_as']:32} {row['description']}")


if __name__ == "__main__":
    main()
