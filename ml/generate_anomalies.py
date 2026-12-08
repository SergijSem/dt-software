"""
Створення синтетичних аномалій на основі реальної телеметрії.

Вхідний файл:
    data/telemetry_raw.csv

Вихідний файл:
    data/telemetry_labeled.csv

Типи аномалій:
    jump  - різкий стрибок;
    drift - поступовий дрейф;
    stuck - зупинка сенсора.

Синтетичні записи додаються окремими рядками.
Початкові записи не змінюються.
"""

import csv
from pathlib import Path
from collections import defaultdict
from statistics import pstdev


NUMERIC_SENSORS = [
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_TMP_05",
    "SIG_SOC_06"
]


def main():
    project_dir = Path(__file__).resolve().parent.parent
    source_file = project_dir / "data" / "telemetry_raw.csv"
    output_file = project_dir / "data" / "telemetry_labeled.csv"

    if not source_file.exists():
        raise FileNotFoundError(
            "Спочатку виконайте export_telemetry.py"
        )

    with source_file.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        reader = csv.DictReader(file)
        fieldnames = reader.fieldnames
        rows = list(reader)

    extra_fields = [
        "source",
        "is_anomaly",
        "anomaly_type",
        "scenario_id",
        "original_value"
    ]
    columns = fieldnames + extra_fields

    result = []

    # Копіюємо реальні записи без зміни їхніх значень
    for row in rows:
        new_row = dict(row)
        new_row["source"] = "real"
        new_row["is_anomaly"] = 0
        new_row["anomaly_type"] = "none"
        new_row["scenario_id"] = ""
        new_row["original_value"] = row["value"]
        result.append(new_row)

    # Відбираємо числові записи другого сеансу
    groups = defaultdict(list)

    for row in rows:
        if (
            row["sensor_id"] in NUMERIC_SENSORS
            and row["field"] == "value"
            and row["session_id"] == "2"
        ):
            groups[row["sensor_id"]].append(row)

    synthetic_count = defaultdict(int)

    for sensor, sensor_rows in sorted(groups.items()):
        sensor_rows.sort(
            key=lambda row: row["timestamp_utc"]
        )

        values = [
            float(row["value"])
            for row in sensor_rows
        ]

        if len(values) < 15:
            print(f"Недостатньо даних для {sensor}")
            continue

        std = pstdev(values)
        scale = (
            std if std > 0
            else max(abs(values[0]) * 0.1, 1.0)
        )

        window = min(
            20,
            max(5, round(len(values) * 0.05))
        )

        positions = [0.15, 0.45, 0.75]

        scenarios = [
            ("jump", "стрибок"),
            ("drift", "дрейф"),
            ("stuck", "зупинка сенсора")
        ]

        for (anomaly_type, label), position in zip(
            scenarios, positions
        ):
            start = round(
                position * (len(sensor_rows) - window)
            )
            segment = sensor_rows[start:start + window]

            for i, original_row in enumerate(segment):
                original_value = float(
                    original_row["value"]
                )

                if anomaly_type == "jump":
                    # Стрибок на перших трьох вимірюваннях
                    if i >= 3:
                        break
                    new_value = original_value + 4 * scale

                elif anomaly_type == "drift":
                    # Поступове відхилення до 3 стандартних відхилень
                    progress = (i + 1) / len(segment)
                    new_value = (
                        original_value + progress * 3 * scale
                    )

                else:
                    # Повторення першого значення сегмента
                    new_value = float(segment[0]["value"])

                synthetic_row = dict(original_row)
                synthetic_row["value"] = repr(new_value)
                synthetic_row["source"] = "synthetic"
                synthetic_row["is_anomaly"] = 1
                synthetic_row["anomaly_type"] = anomaly_type
                synthetic_row["scenario_id"] = (
                    f"{sensor}_{anomaly_type}"
                )
                synthetic_row["original_value"] = (
                    original_row["value"]
                )

                result.append(synthetic_row)
                synthetic_count[anomaly_type] += 1

    result.sort(
        key=lambda row: (
            row["timestamp_utc"],
            row["sensor_id"],
            row["source"],
            row["scenario_id"]
        )
    )

    output_file.parent.mkdir(exist_ok=True)

    with output_file.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=columns
        )
        writer.writeheader()
        writer.writerows(result)

    print("\nСИНТЕТИЧНІ АНОМАЛІЇ СТВОРЕНО")
    print(f"Початкових записів: {len(rows)}")
    print(
        "Додано синтетичних записів: "
        f"{sum(synthetic_count.values())}"
    )

    for anomaly_type, count in sorted(
        synthetic_count.items()
    ):
        print(f"{anomaly_type}: {count}")

    print(f"\nУсього записів: {len(result)}")
    print(f"Файл: {output_file}")
    print("Оригінальний файл не змінено.")


if __name__ == "__main__":
    main()