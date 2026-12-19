"""
Вставка скриншотов в отчёт вместо текстовых меток.

Запуск:  python scripts/insert_shots.py

Скрипт ищет в DOCX абзацы-метки вида
``[ МЕСТО ДЛЯ СКРИНШОТА: <описание> ]`` и заменяет их картинками из папки
``shots/``.

Раскладка по разделам отчёта:

  запросы 1-5      - снимки pgAdmin, по одному на запрос
  прогон pytest    - терминал со списком тестов
  покрытие кода    - сводка 87%, затем детализация по каждому модулю
  checks.sql       - вывод проверок ограничений

Картинки вставляются сразу после своей метки, порядок документа не меняется.
Если для метки подходящих файлов нет, метка остаётся на месте.
"""

from __future__ import annotations

import copy
import pathlib
import re
import sys

import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt, RGBColor

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHOTS = ROOT / "shots"
DOCX = ROOT / "Тестовое задание-2 (отчёт).docx"

MARKER = re.compile(r"^\[\s*МЕСТО ДЛЯ СКРИНШОТА:\s*(.+?)\s*\]$")

WIDTH_CM = 16.0

# описание метки -> (главный файл, детализация, заголовок детализации)
PLACEMENTS = {
    "query_1": ("query_1", [], None),
    "query_2": ("query_2", ["query_1_table"], "Дополнительно к запросу 2"),
    "query_3": ("query_3", [], None),
    "query_4": ("query_4", [], None),
    "query_5": ("query_5", [], None),
    "pytest": ("pytest", [], None),
    "coverage": (
        "coverage_index",
        [
            "coverage_files",
            "coverage_functions",
            "coverage_init",
            "coverage_config",
            "coverage_deps",
            "coverage_main",
            "coverage_notifications",
            "coverage_schemas",
            "coverage_security",
            "coverage_routers_init",
            "coverage_appointments",
            "coverage_auth",
        ],
        "Детализация покрытия по модулям",
    ),
    "checks": ("checks", [], None),
}

ORDER = ["query_1", "query_2", "query_3", "query_4", "query_5", "pytest", "coverage", "checks"]

# понятные подписи к детальным снимкам покрытия
CAPTIONS = {
    "coverage_files": "Список файлов проекта и покрытие по каждому",
    "coverage_functions": "Покрытие по функциям",
    "coverage_init": "app/__init__.py",
    "coverage_config": "app/config.py",
    "coverage_deps": "app/deps.py",
    "coverage_main": "app/main.py",
    "coverage_notifications": "app/notifications.py",
    "coverage_schemas": "app/schemas.py",
    "coverage_security": "app/security.py",
    "coverage_routers_init": "app/routers/__init__.py",
    "coverage_appointments": "app/routers/appointments.py",
    "coverage_auth": "app/routers/auth.py",
}


def pick_key(description: str) -> str | None:
    """Определить, к какой группе относится описание метки.

    Порядок важен: частные признаки проверяются раньше общих, иначе
    описание про покрытие попадёт в группу pytest.
    """
    if re.search(r"покрыти", description, re.IGNORECASE):
        return "coverage"
    if re.search(r"checks", description, re.IGNORECASE):
        return "checks"
    for number in ("1", "2", "3", "4", "5"):
        if re.search(rf"вывод запроса\s*{number}\b", description, re.IGNORECASE):
            return f"query_{number}"
    if re.search(r"pytest", description, re.IGNORECASE):
        return "pytest"
    return None


def clear(paragraph) -> None:
    for run in list(paragraph.runs):
        run._element.getparent().remove(run._element)


def make_paragraph(doc, text: str | None, image: pathlib.Path | None, big: bool = True):
    """Создать абзац с картинкой или текстом."""
    p = doc.add_paragraph()
    if text is not None:
        p.paragraph_format.space_before = Pt(12) if big else Pt(10)
        p.paragraph_format.space_after = Pt(4) if big else Pt(3)
        run = p.add_run(text)
        run.font.name = "Inter"
        run.font.size = Pt(11) if big else Pt(10)
        run.font.bold = big
        run.font.color.rgb = (
            RGBColor(0x10, 0x10, 0x10) if big else RGBColor(0x47, 0x5B, 0xFF)
        )
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(8)
        p.add_run().add_picture(str(image), width=Cm(WIDTH_CM))
    return p


def main() -> None:
    if not SHOTS.exists():
        print(f"нет папки со скриншотами: {SHOTS}")
        raise SystemExit(1)

    doc = docx.Document(DOCX)
    inserted = 0
    missing: list[str] = []

    for paragraph in list(doc.paragraphs):
        text = paragraph.text.strip()
        match = MARKER.match(text)
        if not match:
            continue

        description = match.group(1)
        key = pick_key(description)
        if key is None:
            missing.append(description)
            continue

        main_name, extra_names, extra_title = PLACEMENTS[key]
        main_file = SHOTS / f"{main_name}.png"
        if not main_file.exists():
            missing.append(description)
            continue

        # главный снимок - на место метки
        clear(paragraph)
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.add_run().add_picture(str(main_file), width=Cm(WIDTH_CM))
        inserted += 1
        print(f"вставлен: {description[:50]:52} -> {main_file.name}")

        # детализация - сразу следом, в порядке документа
        if not extra_names:
            continue

        anchor = paragraph._p
        blocks = []
        if extra_title:
            blocks.append(make_paragraph(doc, extra_title, None))
        for name in extra_names:
            path = SHOTS / f"{name}.png"
            if not path.exists():
                continue
            caption = CAPTIONS.get(name, name.replace("_", " "))
            blocks.append(make_paragraph(doc, caption, None, big=False))
            blocks.append(make_paragraph(doc, None, path))

        for block in blocks:
            anchor.addnext(block._p)
            anchor = block._p
            inserted += 1

    doc.save(DOCX)
    print(f"\nвставлено изображений: {inserted}")
    if missing:
        print("не найдено файлов для:")
        for item in missing:
            print(f"  - {item}")


if __name__ == "__main__":
    main()
