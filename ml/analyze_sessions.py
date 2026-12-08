"""
Аналіз сеансів телеметрії електроскутера.

Вхід:
    data/telemetry_raw.csv

Результати:
    reports/session_summary.csv
    reports/telemetry_sessions.png

Сеанс починається після розриву між часовими
мітками понад 60 секунд.
"""

import csv
from pathlib import Path
from datetime import datetime, timedelta
from collections import defaultdict


GAP_THRESHOLD = timedelta(seconds=60)


def main():
    root = Path(__file__).resolve().parent.parent
    input_file = root / "data" / "telemetry_raw.csv"
    reports_dir = root / "reports"
    reports_dir.mkdir(exist_ok=True)

    if not input_file.exists():
        raise FileNotFoundError(input_file)

    with input_file.open(
        encoding="utf-8-sig", newline=""
    ) as file:
        rows = list(csv.DictReader(file))

    # Збираємо всі часові мітки та записи за датчиками
    all_times = set()
    records_by_time = defaultdict(list)

    for row in rows:
        timestamp = datetime.fromisoformat(row["timestamp_utc"])
        all_times.add(timestamp)
        records_by_time[timestamp].append(row)

    sorted_times = sorted(all_times)

    if not sorted_times:
        print("Телеметрію не знайдено.")
        return

    # Сегментація за розривами понад 60 секунд
    sessions = []
    current = [sorted_times[0]]

    for previous, current_time in zip(
        sorted_times, sorted_times[1:]
    ):
        if current_time - previous > GAP_THRESHOLD:
            sessions.append(current)
            current = [current_time]
        else:
            current.append(current_time)

    sessions.append(current)

    sensor_ids = sorted({
        row["sensor_id"] for row in rows
    })

    summary = []

    print("\nАНАЛІЗ СЕАНСІВ ТЕЛЕМЕТРІЇ")
    print("Критерій нового сеансу: розрив понад 60 секунд\n")

    for index, session in enumerate(sessions, 1):
        start = session[0]
        end = session[-1]
        duration = end - start

        session_records = [
            row
            for timestamp in session
            for row in records_by_time[timestamp]
        ]

        counts = defaultdict(int)
        for row in session_records:
            counts[row["sensor_id"]] += 1

        item = {
            "session_id": index,
            "start_utc": start.isoformat(),
            "end_utc": end.isoformat(),
            "duration_seconds": round(duration.total_seconds(), 3),
            "duration_minutes": round(duration.total_seconds() / 60, 2),
            "unique_timestamps": len(session),
            "total_records": len(session_records),
        }

        for sensor in sensor_ids:
            item[sensor] = counts[sensor]

        summary.append(item)

        print(f"СЕАНС {index}")
        print(f"  Початок: {start}")
        print(f"  Завершення: {end}")
        print(f"  Тривалість: {duration}")
        print(f"  Унікальних часових міток: {len(session)}")
        print(f"  Усього записів: {len(session_records)}")

        for sensor in sensor_ids:
            print(f"  {sensor}: {counts[sensor]}")

        if index < len(sessions):
            next_start = sessions[index][0]
            gap = next_start - end
            print(f"  Перерва до наступного сеансу: {gap}")

        print()

    # Збереження таблиці результатів
    summary_file = reports_dir / "session_summary.csv"

    columns = [
        "session_id", "start_utc", "end_utc",
        "duration_seconds", "duration_minutes",
        "unique_timestamps", "total_records"
    ] + sensor_ids

    with summary_file.open(
        "w", encoding="utf-8-sig", newline=""
    ) as file:
        writer = csv.DictWriter(file, fieldnames=columns)
        writer.writeheader()
        writer.writerows(summary)

    print(f"Таблицю збережено: {summary_file}")


    # Побудова графіка часової шкали
    try:
        import matplotlib.pyplot as plt
        import matplotlib.dates as mdates

        fig, ax = plt.subplots(figsize=(13, 5))

        for index, session in enumerate(sessions):
            start = session[0]
            end = session[-1]
            duration = end - start
            duration_minutes = duration.total_seconds() / 60

            start_num = mdates.date2num(start)
            end_num = mdates.date2num(end)

            ax.barh(
                index,
                end_num - start_num,
                left=start_num,
                height=0.48
            )

            # Підпис тривалості праворуч від смуги
            ax.annotate(
                f"{duration_minutes:.2f} хв",
                xy=(end_num, index),
                xytext=(7, 0),
                textcoords="offset points",
                ha="left",
                va="center",
                fontsize=10
            )

        ax.set_yticks(range(len(sessions)))
        ax.set_yticklabels([
            f"Сеанс {i}" for i in range(1, len(sessions) + 1)
        ])

        ax.xaxis_date()
        ax.xaxis.set_major_formatter(
            mdates.DateFormatter("%H:%M:%S")
        )

        ax.set_title(
            "Часова шкала сеансів телеметрії електроскутера"
        )
        ax.set_xlabel("Час (UTC), 3 грудня 2026 року")
        ax.set_ylabel("Сеанси")

        ax.grid(axis="x", linestyle="--", alpha=0.4)
        ax.margins(x=0.12)

        fig.tight_layout()

        chart_file = reports_dir / "telemetry_sessions.png"
        fig.savefig(chart_file, dpi=180, bbox_inches="tight")
        plt.close(fig)

        print(f"Графік збережено: {chart_file}")

    except ImportError:
        print(
            "\nДля побудови графіка встановіть matplotlib:"
            "\npython -m pip install matplotlib"
        )

if __name__ == "__main__":
    main()
