"""
Експорт телеметрії електроскутера з InfluxDB у CSV.

Результат:
    data/telemetry_raw.csv

Використовуються змінні середовища з .env:
    INFLUXDB_URL
    INFLUXDB_TOKEN
    INFLUXDB_ORG
    INFLUXDB_BUCKET
"""

import os
import csv
from pathlib import Path
from datetime import timedelta
from dotenv import load_dotenv
from influxdb_client import InfluxDBClient


def main():
    project_dir = Path(__file__).resolve().parent.parent
    load_dotenv(project_dir / ".env")

    org = os.getenv("INFLUXDB_ORG")
    bucket = os.getenv("INFLUXDB_BUCKET")
    url = os.getenv("INFLUXDB_URL", "http://localhost:8086")
    token = os.getenv("INFLUXDB_TOKEN")

    if not all([org, bucket, token]):
        raise RuntimeError(
            "Перевірте INFLUXDB_ORG, INFLUXDB_BUCKET "
            "та INFLUXDB_TOKEN у файлі .env"
        )

    client = InfluxDBClient(url=url, token=token, org=org)

    try:
        query = f'''
        from(bucket: "{bucket}")
            |> range(start: -7d)
            |> filter(fn: (r) =>
                r._measurement == "telemetry" and
                r.object_id == "scooter_01" and
                (r._field == "value" or r._field == "value_bool")
            )
            |> keep(columns: ["_time", "_field", "_value",
                              "sensor_id", "name", "unit"])
        '''

        tables = client.query_api().query(query, org=org)

        records = []
        all_times = set()

        for table in tables:
            for record in table.records:
                timestamp = record.get_time()
                all_times.add(timestamp)

                records.append({
                    "timestamp_utc": timestamp.isoformat(),
                    "sensor_id": record.values.get("sensor_id", ""),
                    "name": record.values.get("name", ""),
                    "field": record.get_field(),
                    "value": record.get_value(),
                    "unit": record.values.get("unit", "")
                })

        if not records:
            print("Телеметрію не знайдено.")
            return

        # Поділ на сеанси за розривами понад 60 секунд
        sorted_times = sorted(all_times)
        sessions = []
        current = [sorted_times[0]]

        for previous, current_time in zip(
            sorted_times, sorted_times[1:]
        ):
            if current_time - previous > timedelta(seconds=60):
                sessions.append(current)
                current = [current_time]
            else:
                current.append(current_time)

        sessions.append(current)

        # Присвоєння кожному запису номера сеансу
        for row in records:
            from datetime import datetime
            timestamp = datetime.fromisoformat(row["timestamp_utc"])

            for session_id, session in enumerate(sessions, 1):
                if session[0] <= timestamp <= session[-1]:
                    row["session_id"] = session_id
                    break

        records.sort(
            key=lambda row: (
                row["timestamp_utc"],
                row["sensor_id"]
            )
        )

        output_dir = project_dir / "data"
        output_dir.mkdir(exist_ok=True)
        output_file = output_dir / "telemetry_raw.csv"

        columns = [
            "timestamp_utc", "session_id", "sensor_id",
            "name", "field", "value", "unit"
        ]

        with output_file.open(
            "w", encoding="utf-8-sig", newline=""
        ) as file:
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            writer.writerows(records)

        print("\nЕКСПОРТ ЗАВЕРШЕНО")
        print(f"Файл: {output_file}")
        print(f"Усього записів: {len(records)}")
        print(f"Унікальних часових міток: {len(all_times)}")
        print(f"Кількість сеансів: {len(sessions)}")

        print("\nЗаписи за сигналами:")
        counts = {}

        for row in records:
            sensor = row["sensor_id"]
            counts[sensor] = counts.get(sensor, 0) + 1

        for sensor, count in sorted(counts.items()):
            print(f"{sensor}: {count}")

    finally:
        client.close()


if __name__ == "__main__":
    main()