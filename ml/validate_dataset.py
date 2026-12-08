"""
Перевірка набору реальної телеметрії.

Вхідний файл:
    data/telemetry_raw.csv

Перевіряються:
    - наявність файлу та колонок;
    - кількість записів за сеансами;
    - типи телеметричних значень;
    - пропущені значення;
    - повністю повторювані записи.
"""

import csv
from pathlib import Path
from collections import Counter


def main():
    project_dir = Path(__file__).resolve().parent.parent
    input_file = project_dir / "data" / "telemetry_raw.csv"

    if not input_file.exists():
        raise FileNotFoundError(
            f"Не знайдено файл: {input_file}. "
            "Спочатку виконайте export_telemetry.py"
        )

    with input_file.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)
        rows = list(reader)
        columns = reader.fieldnames

    print("ПЕРЕВІРКА НАБОРУ ДАНИХ")
    print(f"Файл існує: {input_file.exists()}")
    print(f"Кількість рядків: {len(rows)}")
    print(f"Колонки: {columns}")

    print("\nКількість записів за сеансами:")
    for session, count in sorted(
        Counter(row["session_id"] for row in rows).items()
    ):
        print(f"Сеанс {session}: {count}")

    print("\nКількість записів за типами:")
    for field, count in sorted(
        Counter(row["field"] for row in rows).items()
    ):
        print(f"{field}: {count}")

    print("\nПеревірка пропущених значень:")
    checked_columns = [
        "timestamp_utc", "session_id",
        "sensor_id", "field", "value"
    ]

    for column in checked_columns:
        missing = sum(
            not row[column].strip()
            for row in rows
        )
        print(f"{column}: {missing}")

    print("\nПерші 5 записів:")
    for row in rows[:5]:
        print(row)

    duplicates = len(rows) - len({
        tuple(row.items()) for row in rows
    })

    print("\nКількість повністю повторюваних записів:")
    print(duplicates)


if __name__ == "__main__":
    main()