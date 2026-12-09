import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

from database_manager import database_manager


HOST = "127.0.0.1"
PORT = 8766

ALLOWED_SIGNALS = {
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_TMP_05",
    "SIG_SOC_06",
}

ALLOWED_RANGES = {
    "1m": "-1m",
    "5m": "-5m",
    "15m": "-15m",
    "1h": "-1h",
    "6h": "-6h",
    "24h": "-24h",
    "7d": "-7d",
}


class HistoryHandler(BaseHTTPRequestHandler):

    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")

        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_json({})

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path != "/api/history":
            self.send_json({"error": "Endpoint not found"}, 404)
            return

        params = parse_qs(parsed.query)

        signal = params.get("signal", ["SIG_VEL_01"])[0]
        period = params.get("range", ["15m"])[0]

        if signal not in ALLOWED_SIGNALS:
            self.send_json({"error": "Unknown signal"}, 400)
            return

        if period not in ALLOWED_RANGES:
            self.send_json({"error": "Unsupported time range"}, 400)
            return

        try:
            query = f'''
                from(bucket: "{database_manager.bucket}")
                    |> range(start: {ALLOWED_RANGES[period]})
                    |> filter(fn: (r) =>
                        r._measurement == "telemetry" and
                        r.object_id == "scooter_01" and
                        r.sensor_id == "{signal}" and
                        r._field == "value"
                    )
                    |> sort(columns: ["_time"])
            '''

            tables = database_manager.client.query_api().query(
                query=query,
                org=database_manager.org
            )

            points = []

            for table in tables:
                for record in table.records:
                    points.append({
                        "time": record.get_time().isoformat(),
                        "value": record.get_value()
                    })

            self.send_json({
                "signal": signal,
                "range": period,
                "count": len(points),
                "points": points
            })

        except Exception:
            logging.exception("Помилка отримання історичних даних")
            self.send_json({"error": "History query failed"}, 500)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    database_manager.connect()

    server = ThreadingHTTPServer((HOST, PORT), HistoryHandler)

    print(f"History API запущено: http://localhost:{PORT}")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nЗупинка History API...")
    finally:
        server.server_close()
        database_manager.close()
