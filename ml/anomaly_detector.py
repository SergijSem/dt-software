"""
КП6. Крок 5. Потокове виявлення аномалій.

Використовує навчену модель One-Class SVM.
Формує 30 ознак за рухомим 10-секундним вікном.
"""

from collections import defaultdict, deque
from pathlib import Path

import joblib
import pandas as pd


PROJECT_DIR = Path(__file__).resolve().parent.parent
MODEL_FILE = PROJECT_DIR / "models" / "one_class_svm_pipeline.joblib"

SENSORS = [
    "SIG_VEL_01",
    "SIG_RPM_02",
    "SIG_TMP_05",
    "SIG_CUR_03",
    "SIG_VOL_04",
    "SIG_SOC_06",
]

FEATURE_COLUMNS = [
    f"{sensor}_{feature}"
    for sensor in SENSORS
    for feature in (
        "mean_10s",
        "std_10s",
        "min_10s",
        "max_10s",
        "diff",
    )
]


class AnomalyDetector:
    """Потоковий детектор аномалій на основі One-Class SVM."""

    def __init__(self, model_path=MODEL_FILE):
        if not model_path.exists():
            raise FileNotFoundError(
                f"Не знайдено модель: {model_path}"
            )

        self.model = joblib.load(model_path)

        self.history = defaultdict(deque)
        self.last_scored_second = None
        self.last_timestamp = None

        self.prediction_count = 0
        self.anomaly_count = 0

        logging_message = (
            f"Завантажено ML-модель: {model_path.name}"
        )
        print(f"[ML] {logging_message}")

    def reset(self):
        """Скидання історії при початку нового сеансу."""

        self.history.clear()
        self.last_scored_second = None
        self.last_timestamp = None

    def update(self, data, timestamp):
        """
        Додає вимірювання та за можливості виконує прогноз.

        Повертає None, якщо ще недостатньо даних.
        Повертає словник, якщо сформовано новий прогноз.
        """

        sensor_id = data.get("sensor_id")

        if sensor_id not in SENSORS:
            return None

        value = data.get("value")

        if not isinstance(value, (int, float)) or isinstance(value, bool):
            return None

        timestamp = pd.Timestamp(timestamp)

        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        # Новий сеанс: не переносимо історію через розрив понад 60 с.
        if (
            self.last_timestamp is not None
            and (timestamp - self.last_timestamp).total_seconds() > 60
        ):
            self.reset()

        self.last_timestamp = timestamp

        self.history[sensor_id].append((timestamp, float(value)))

        # Зберігаємо лише останні 120 секунд.
        cutoff = timestamp - pd.Timedelta(seconds=120)

        for sensor in SENSORS:
            values = self.history[sensor]

            while values and values[0][0] < cutoff:
                values.popleft()

        # Аналізуємо лише завершену секунду.
        current_second = timestamp.floor("s")
        target_second = current_second - pd.Timedelta(seconds=1)

        if (
            self.last_scored_second is not None
            and target_second <= self.last_scored_second
        ):
            return None

        features = self._make_features()

        if features is None or target_second not in features.index:
            return None

        row = features.loc[[target_second], FEATURE_COLUMNS]

        if row.isna().any(axis=None):
            return None

        prediction = int(self.model.predict(row)[0])
        score = float(self.model.decision_function(row)[0])

        self.last_scored_second = target_second
        self.prediction_count += 1

        is_anomaly = prediction == -1

        if is_anomaly:
            self.anomaly_count += 1

        return {
            "detector": "One-Class SVM",
            "is_anomaly": is_anomaly,
            "prediction": prediction,
            "anomaly_score": score,
            "timestamp": target_second.isoformat(),
            "window_seconds": 10,
            "feature_count": len(FEATURE_COLUMNS),
        }

    def _make_features(self):
        """Повторює підготовку часових ознак із навчального скрипту."""

        records = []

        for sensor in SENSORS:
            for timestamp, value in self.history[sensor]:
                records.append({
                    "timestamp": timestamp,
                    "sensor_id": sensor,
                    "value": value,
                })

        if not records:
            return None

        data = pd.DataFrame(records)

        frame = data.pivot_table(
            index="timestamp",
            columns="sensor_id",
            values="value",
            aggfunc="mean",
        )

        frame = frame.sort_index().resample("1s").mean()
        frame = frame.reindex(columns=SENSORS)

        frame = frame.interpolate(
            method="time",
            limit=15,
            limit_area="inside",
        )

        rolling = frame.rolling(
            window=10,
            min_periods=10,
        )

        features = pd.DataFrame(index=frame.index)

        for sensor in SENSORS:
            features[f"{sensor}_mean_10s"] = rolling[sensor].mean()
            features[f"{sensor}_std_10s"] = rolling[sensor].std()
            features[f"{sensor}_min_10s"] = rolling[sensor].min()
            features[f"{sensor}_max_10s"] = rolling[sensor].max()
            features[f"{sensor}_diff"] = frame[sensor].diff()

        return features.dropna()