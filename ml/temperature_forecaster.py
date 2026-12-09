from collections import deque
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


class TemperatureForecaster:
    """Прогноз температури двигуна на наступні 10 секунд."""

    SENSOR_ID = "SIG_TMP_05"
    SAMPLE_INTERVAL_SECONDS = 10

    def __init__(self, model_path="models/temperature_forecast.joblib"):
        artifact = joblib.load(Path(model_path))

        self.model = artifact["model"]
        self.features = artifact["feature_columns"]
        self.interval_error = float(artifact["interval_error"])
        self.threshold = float(artifact["threshold_c"])

        self.history = deque(maxlen=5)
        self.last_timestamp = None

    def update(self, data, timestamp):
        if data.get("sensor_id") != self.SENSOR_ID:
            return None

        try:
            value = float(data["value"])
        except (TypeError, ValueError, KeyError):
            return None

        timestamp_key = str(timestamp)
        if timestamp_key == self.last_timestamp:
            return None

        self.last_timestamp = timestamp_key
        self.history.append(value)

        if len(self.history) < 5:
            return None

        values = list(self.history)

        features = {
            "temp_now": values[-1],
            "lag_1": values[-2],
            "lag_2": values[-3],
            "lag_3": values[-4],
            "mean_3": float(np.mean(values[-3:])),
            "mean_5": float(np.mean(values)),
            "std_5": float(np.std(values, ddof=1)),
            "slope_3": (values[-1] - values[-4]) / 3,
        }

        frame = pd.DataFrame(
            [[features[name] for name in self.features]],
            columns=self.features,
        )

        prediction = float(self.model.predict(frame)[0])
        current = values[-1]
        slope_per_second = features["slope_3"] / self.SAMPLE_INTERVAL_SECONDS

        if current >= self.threshold:
            time_to_threshold = 0.0
        elif slope_per_second > 0:
            time_to_threshold = (self.threshold - current) / slope_per_second
        else:
            time_to_threshold = None

        return {
            "sensor_id": self.SENSOR_ID,
            "current_temperature": current,
            "predicted_temperature": prediction,
            "lower_90": prediction - self.interval_error,
            "upper_90": prediction + self.interval_error,
            "horizon_seconds": self.SAMPLE_INTERVAL_SECONDS,
            "threshold_c": self.threshold,
            "time_to_threshold_seconds": (
                round(time_to_threshold, 1)
                if time_to_threshold is not None
                else None
            ),
            "timestamp": timestamp_key,
        }
